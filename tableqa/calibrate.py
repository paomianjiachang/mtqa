"""Regularized comparison on aggregate scores. No individual ground truth."""

import json
import re
import unicodedata
from collections import Counter
from decimal import Decimal
from functools import lru_cache

import numpy as np

from .schema import string, valid


@lru_cache(None)
def clean(fmt, x, variant):
    def key(a):
        if isinstance(a, str):
            if variant == 0:
                return a.strip()
            b = unicodedata.normalize("NFKC", a).casefold()
            b = re.sub(r"\s+", "", b)
            if variant == 2:
                b = re.sub("[,，、。:：;；$%]", "", b)
                if re.fullmatch(r"[-+]?\d+(?:\.\d+)?", b):
                    return Decimal(b)
            return b
        if isinstance(a, list):
            return tuple(map(key, a))
        if isinstance(a, dict):
            return tuple((k, key(a[k])) for k in sorted(a))
        return a

    if fmt == "number":
        try:
            return Decimal(x.replace(",", ""))
        except ArithmeticError:
            pass
    if fmt.startswith("json"):
        try:
            return key(json.loads(x, parse_float=Decimal))
        except Exception:
            pass
    return key(x)


def posterior(policy, books, points, u, level, baseline, trust, noise, exclude=()):
    # Relative scores by submission. Smooth the log probabilities to avoid treating a change
    # as a known improvement. Includes the option that no proposed value matches.
    hist = []
    prior = []
    refs = []
    ids = []
    m = len(books)
    for i, b in policy.base.items():
        choices = [clean(policy.questions[i].answer_format, h[i], level) for h in books]
        base = clean(policy.questions[i].answer_format, b, level)
        tags = list(dict.fromkeys(choices))
        votes = Counter(
            clean(policy.questions[i].answer_format, x, level)
            for x in policy.options(i, u).values()
        )
        judge = policy.records[i].get("judge", {})
        ct = policy.records[i]["category"]
        if judge.get("sure"):
            votes[
                clean(policy.questions[i].answer_format, string(judge.get("a")), level)
            ] += 0.55
        mass = {
            "结构": -2.0,
            "字段组合": -0.8,
            "数组": -0.25,
            "数值": 1.5,
            "语言": 0.6,
            "列数": 0.7,
            "文本": 0.65,
        }.get(ct, 0)
        if policy.records[i].get("proof"):
            mass += 1.1
        for z in tags:
            row = [int(a == z) for a in choices]
            vote = votes[z] / max(sum(votes.values()), 1)
            hist.append(row)
            prior.append(
                mass
                + baseline * (z == base)
                + trust * vote
                + 0.55 * np.log(1 + sum(row))
            )
            refs.append((i, z))
            ids.append(i - 1)
        hist.append([0] * m)
        prior.append(0)
        refs.append((i, None))
        ids.append(i - 1)
    X = np.array(hist, float)
    ids = np.array(ids)
    prior = np.array(prior, float)
    reg = np.eye(m) * noise
    # Remove the selected measurements, but keep the candidate pool fixed.
    for ix in exclude:
        reg[ix, ix] = 1e9
    w = np.zeros(m)

    def calc(w):
        a = prior + X @ w
        hi = np.full(len(policy.base), -np.inf)
        np.maximum.at(hi, ids, a)
        z = np.exp(a - hi[ids])
        den = np.bincount(ids, z)
        p = z / den[ids]
        return (hi + np.log(den)).sum() - points @ w + 0.5 * w @ reg @ w, p

    for _ in range(25):
        ll, p = calc(w)
        err = p @ X - points + reg @ w
        if abs(err).max() < 1e-6:
            break
        weighted = p[:, None] * X
        avg = np.zeros((len(policy.base), m))
        np.add.at(avg, ids, weighted)
        H = weighted.T @ X - avg.T @ avg + reg
        delta = np.linalg.solve(H, err)
        for j in range(13):
            n = w - delta * 2.0 ** (-j)
            if calc(n)[0] < ll:
                break
        w = n
    return dict(zip(refs, calc(w)[1]))


def compare(policy, u, books, scores):
    if len(books) != 18 or len(scores) != 18:
        raise ValueError("18 historical runs required")
    points = np.array([round(s * len(policy.base) / 100) for s in scores], float)
    if not all(
        round(100 * int(k) / len(policy.base), 1) == s for k, s in zip(points, scores)
    ):
        raise ValueError("inconsistent historical score")
    sets = []
    for level in [0, 1, 2]:
        for base, trust, noise in [
            (0.4, 1.9, 0.8),
            (0.9, 1.25, 2),
            (1.2, 2.4, 1.2),
            (0.65, 0.6, 0.5),
        ]:
            sets.append(
                (level, posterior(policy, books, points, u, level, base, trust, noise))
            )
    groups = [
        (0, 1, 2, 3, 4),
        (5, 6),
        (7, 8),
        (10,),
        (11,),
        (12,),
        (13,),
        (14,),
        (15, 16),
        (17,),
    ]
    stability = [
        posterior(policy, books, points, u, 1, 0.75, 1.7, 1.2, group)
        for group in groups
    ]
    ans = []
    for i, b in policy.base.items():
        if policy.records[i]["category"] in ("结构", "标题", "单值JSON"):
            continue
        pool = policy.options(i, u)
        if policy.records[i].get("judge", {}).get("sure"):
            pool["judge"] = string(policy.records[i]["judge"].get("a"))
        for v in dict.fromkeys(h[i] for h in books):
            if v == b or not valid(policy.questions[i], v):
                continue
            sup = [
                k
                for k, x in pool.items()
                if clean(policy.questions[i].answer_format, v, 1)
                == clean(policy.questions[i].answer_format, x, 1)
            ]
            if not sup:
                continue
            delta = [
                float(
                    p[i, clean(policy.questions[i].answer_format, v, level)]
                    - p[i, clean(policy.questions[i].answer_format, b, level)]
                )
                for level, p in sets
            ]
            margin = [
                float(
                    p[i, clean(policy.questions[i].answer_format, v, 1)]
                    - p[i, clean(policy.questions[i].answer_format, b, 1)]
                )
                for p in stability
            ]
            ans.append(
                dict(
                    id=i,
                    value=v,
                    signals=sup,
                    mean=round(float(np.mean(delta)), 4),
                    positive=sum(x > 0.01 for x in delta),
                    low=round(min(delta), 4),
                    high=round(max(delta), 4),
                    stable=sum(x > 0 for x in margin),
                    worst_holdout=round(min(margin), 4),
                )
            )
    return sorted(ans, key=lambda x: -x["mean"])
