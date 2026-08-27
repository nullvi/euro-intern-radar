"""En son ham Arbeitnow dosyasini oku ve semayi dogrula.

Tablo tasarimindan once calistirilir. Kolon secimi ve source_id adayi
bu ciktiya gore belirlenir, tahminle degil.

Kullanim:  python seeking_the_json.py
"""

import glob
import json
from collections import Counter

RAW_GLOB = "data/raw/**/*.json"


def load_latest():
    files = sorted(glob.glob(RAW_GLOB, recursive=True))
    if not files:
        raise SystemExit(f"Ham dosya bulunamadi: {RAW_GLOB}")
    path = files[-1]
    with open(path, encoding="utf-8") as f:
        return path, json.load(f)


def rule(title):
    print(f"\n{'=' * 60}\n{title}\n{'=' * 60}")


def main():
    path, raw = load_latest()

    rule("DOSYA")
    print(f"yol       : {path}")
    print(f"ust tip   : {type(raw).__name__}")

    # Eski (liste) ve yeni (sozluk) bicimini tolere et
    if isinstance(raw, dict):
        print(f"ust anahtarlar ({len(raw)}): {list(raw.keys())}")
        rule("UST SEVIYE ANAHTARLAR - tip ve deger")
        for key, value in raw.items():
            if isinstance(value, list):
                print(f"{key:12} | list  | {len(value)} eleman")
            elif isinstance(value, dict):
                print(f"{key:12} | dict  | anahtarlar: {list(value.keys())}")
            else:
                print(f"{key:12} | {type(value).__name__:5} | {value!r}")
        jobs = raw["data"]
    else:
        print("uyari: dosya liste bicimde (eski surum)")
        jobs = raw

    rule("KAYIT SAYISI")
    print(f"data icindeki ilan sayisi: {len(jobs)}")

    rule("ILK KAYDIN ANAHTARLARI")
    first_keys = list(jobs[0].keys())
    for k in first_keys:
        print(f"  - {k}")

    rule("ALAN PROFILI - tip / bos oran / ornek")
    for key in first_keys:
        types = Counter(type(job.get(key)).__name__ for job in jobs)
        empty = sum(1 for job in jobs if job.get(key) in (None, "", [], {}))
        sample = next(
            (job[key] for job in jobs if job.get(key) not in (None, "", [], {})),
            None,
        )
        sample_txt = repr(sample)
        if len(sample_txt) > 60:
            sample_txt = sample_txt[:57] + "..."
        types_txt = ", ".join(f"{t}:{c}" for t, c in types.most_common())
        print(f"{key:16} | {types_txt:20} | bos {empty:>3}/{len(jobs)} | {sample_txt}")

    rule("SOURCE_ID ADAYLARI - benzersizlik")
    for key in first_keys:
        values = [job.get(key) for job in jobs]
        if any(isinstance(v, (list, dict)) for v in values):
            continue
        uniq = len(set(values))
        flag = "UNIQUE" if uniq == len(jobs) else ""
        print(f"{key:16} | {uniq:>4}/{len(jobs)} benzersiz {flag}")

    rule("ORNEK KAYIT (tam)")
    print(json.dumps(jobs[0], ensure_ascii=False, indent=2)[:4000])

    rule("TUM DOSYALARDAKI ANAHTAR BIRLESIMI")
    all_keys = Counter()
    for job in jobs:
        all_keys.update(job.keys())
    for key, count in all_keys.most_common():
        mark = "" if count == len(jobs) else "  <- her kayitta yok"
        print(f"{key:16} | {count}/{len(jobs)}{mark}")


if __name__ == "__main__":
    main()
