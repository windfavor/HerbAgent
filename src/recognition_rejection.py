"""Calibrate an abstention rule from known views and out-of-scope examples."""

import numpy as np
import torch


VERSION = "softmax-cosine-v1"
# Keep a small buffer around negatives to allow for browser preprocessing differences.
SCORE_BUFFER = 0.015
COSINE_BUFFER = 0.010


def assess(head, prototypes, vectors):
    with torch.no_grad():
        scores = head(torch.from_numpy(vectors)).softmax(dim=1).numpy()
    predictions = scores.argmax(axis=1)
    confidence = scores[np.arange(len(scores)), predictions]
    similarities = np.array([
        np.max(prototypes[label] @ vector) for label, vector in zip(predictions, vectors)
    ])
    return predictions, confidence, similarities


def calibrate(head, fit_head, embeddings, targets, groups, negatives, controls, data_version, runtime):
    vectors = embeddings.numpy()
    labels = targets.numpy()
    prototypes = [vectors[labels == index] for index in range(head.out_features)]
    negative = assess(head, prototypes, negatives.numpy())
    control = assess(head, prototypes, controls.numpy()) if len(controls) else None
    measured = np.concatenate(list(runtime.values()), axis=0) if runtime else np.empty((0, 2))
    guard_scores = np.r_[negative[1], control[1] if control else [], measured[:, 0]]
    guard_cosines = np.r_[negative[2], control[2] if control else [], measured[:, 1]]
    out_of_fold = []

    for group in np.unique(groups):
        fit = groups != group
        held = ~fit
        if len(np.unique(labels[fit])) != head.out_features:
            # A one-source class cannot be checked without including its only source.
            continue
        fold_head = fit_head(embeddings[fit], targets[fit], head.out_features, balanced=True)
        remaining = [vectors[fit & (labels == index)] for index in range(head.out_features)]
        predictions, scores, similarities = assess(fold_head, remaining, vectors[held])
        out_of_fold.extend(zip(predictions == labels[held], scores, similarities))

    if not out_of_fold:
        raise ValueError("拒识校准需要能留出来源组的已知样本。")

    correct, known_scores, known_cosines = np.asarray(out_of_fold).T
    score_options = np.clip(np.r_[0.50, guard_scores + SCORE_BUFFER], 0.50, 1.0)
    cosine_options = np.clip(np.r_[0.50, guard_cosines + COSINE_BUFFER], 0.50, 1.0)
    options = []
    for score in score_options:
        for cosine in cosine_options:
            if np.any((guard_scores >= score) & (guard_cosines >= cosine)):
                continue
            accepted = (known_scores >= score) & (known_cosines >= cosine)
            quality = (int(np.sum(accepted * correct)), -int(np.sum(accepted * (1 - correct))))
            options.append((quality, float(score), float(cosine)))

    if not options:
        raise ValueError("当前负样本无法找到可用的拒识阈值。")
    (correct_accepted, wrong_accepted), score, cosine = max(options)
    if correct_accepted == 0:
        raise ValueError("所给样本无法校准出可识别已知类的拒识阈值。")

    rule = {
        "version": VERSION,
        "calibration_data_version": data_version,
        "min_score": score,
        "min_cosine": cosine,
        "prototypes": [np.round(values.astype(np.float64), 6).tolist() for values in prototypes],
    }
    stats = {
        "group_holdout_total": len(out_of_fold),
        "group_holdout_correct_before_rejection": int(correct.sum()),
        "group_holdout_correct_accepted": correct_accepted,
        "group_holdout_wrong_accepted": -wrong_accepted,
        "negative_rejected": int(np.sum((negative[1] < score) | (negative[2] < cosine))),
        "negative_total": len(negative[1]),
    }
    if control is not None:
        stats["control_rejected"] = int(np.sum((control[1] < score) | (control[2] < cosine)))
        stats["control_total"] = len(control[1])
    for split, measures in runtime.items():
        stats[f"browser_{split}_rejected"] = int(np.sum((measures[:, 0] < score) | (measures[:, 1] < cosine)))
        stats[f"browser_{split}_total"] = len(measures)
    return rule, stats
