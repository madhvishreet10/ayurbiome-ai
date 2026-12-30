"""Read-only retrieval evaluation against locally imported SARIT editions."""

import time
import argparse
from concurrent.futures import ThreadPoolExecutor
from math import ceil
import classical_retrieval as cr

# Keep development failures separate from new probes.
DEVELOPMENT = [
    ("Which three doshas are listed in Ashtanga Hridaya?", "Ah.1.1.006c"),
    ("अष्टाङ्गहृदय में मन के दो दोष कौन से हैं?", "Ah.1.1.021c"),
    ("What are the two types of potency in Hridaya?", "Ah.1.1.017a"),
    ("Hridaya mein vipaka ke teen bhed kya hain?", "Ah.1.1.017c"),
    ("What is the relation of sleep to strength in Hridaya?", "Ah.1.7.053c"),
    ("How does Hridaya describe daily oil massage?", "Ah.1.2.008a"),
]

# Frozen before first scoring. Never add these locators to search priors.
CHALLENGE = [
    ("अष्टाङ्गहृदय के अनुसार रोगी की परीक्षा कैसे करें?", "Ah.1.1.022a"),
    ("Which passage distinguishes shodhana from shamana in Hridaya?", "Ah.1.1.025a"),
    ("Hridaya mein brahma muhurta mein kab uthna chahiye?", "Ah.1.2.001a"),
    ("How does Hridaya relate disease to dosha imbalance?", "Ah.1.1.020a"),
    ("Aṣṭāṅgahṛdaya: jāṅgala and ānūpa, vāta or kapha?", "Ah.1.1.023c"),
    ("अष्टाङ्गहृदये पित्तस्य विशेषस्थानं किम्?", "Ah.1.12.002c"),
    ("Which signs follow excessive exercise according to Hridaya?", "Ah.1.2.013c"),
    (
        "Which Hridaya passage links loss of sleep with heaviness of the head?",
        "Ah.1.7.064a",
    ),
    ("Where does Hridaya mention śleṣma-pitta-jvara with bitter taste?", "Ah.3.2.026c"),
    ("What verse in Hridaya mentions prameha and meda together?", "Ah.1.15.020c"),
]

TRANSFER = [
    (
        "Which Charaka passage describes hita and ahita in relation to sukha?",
        "Ca.1.1.41ab",
    ),
    ("Where does Caraka list sāmānya and viśeṣa with karma?", "Ca.1.1.28cd"),
    ("Charaka mein srotas aur jvara saath kahan hain?", "Ca.1.21.48ab"),
    ("Charaka: which passage mentions prameha and duṣṭa medas?", "Ca.1.17.104ab"),
    ("What does Sushruta say is the purpose of Ayurveda?", "Su.1.1.14"),
    ("Where does Suśruta list śalya and śālākya with rasāyana?", "Su.1.1.7"),
    ("सुश्रुत में कायचिकित्सा और ज्वर का उल्लेख कहाँ है?", "Su.1.1.8.3"),
    ("In Hridaya where does samana vayu reside relative to agni?", "Ah.1.12.008a"),
    ("Where does Hridaya associate apana with vasti?", "Ah.1.12.009a"),
    (
        "Which Hridaya passage describes vyāna in the heart and its movement?",
        # 006c names Vyāna and the heart. 007a continues with the movements.
        "Ah.1.12.006c",
    ),
]


# Additional probes on five editions, separated from the reviewed sets above.
AUDIT = [
    ("How does Charaka distinguish agni according to bala?", "Ca.3.6.12"),
    ("Charaka: what kind of śotha accompanies sandhigata anila?", "Ca.6.28.37"),
    (
        "Where does Sushruta discuss agni and pitta prakriti in relation to shalya?",
        "Su.1.12.14",
    ),
    ("Hridaya mein grahani ka bala aur agni ka kya sambandh hai?", "Ah.2.3.053a"),
    ("Which Sangraha passage classifies agni by bala?", "AS.Śā.6.32"),
    ("Where does Sangraha mention varṣāsu, pitta and jvara?", "AS.ni.2.52"),
    ("भेल में वात और अग्नि का उल्लेख कहाँ मिलता है?", "BS.1.16.10"),
    ("How does Bhela describe competing views of viṣama jvara and pitta?", "BS.6.2.1"),
]


def evaluate(cases):
    hits = []
    for question, expected in cases:
        assert not cr.anchors(cr.fold(question), cr.concepts(cr.fold(question)))
        start = time.monotonic()
        results = [r["source_identifier"] for r in cr.retrieve(question)]
        rank = results.index(expected) + 1 if expected in results else 0
        hits.append(rank)
        print(
            expected,
            rank or "miss",
            round(1000 * (time.monotonic() - start)),
            "ms",
            results[:2],
            flush=True,
        )
    print(
        "Recall at 1/5/12",
        hits.count(1),
        sum(0 < i <= 5 for i in hits),
        sum(bool(i) for i in hits),
        "of",
        len(hits),
    )


def benchmark(cases, workers):
    def measure(case):
        start = time.monotonic()
        rows = cr.retrieve(case[0])
        return (1000 * (time.monotonic() - start), bool(rows))

    with ThreadPoolExecutor(workers) as executor:
        samples = list(executor.map(measure, cases))
    times = sorted(t for t, _ in samples)
    print(
        "workers",
        workers,
        "nonempty",
        sum(hit for _, hit in samples),
        "of",
        len(samples),
        "p50/p95/max ms",
        *[round(times[ceil(len(times) * p) - 1]) for p in (0.5, 0.95, 1)],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--benchmark", action="store_true")
    args = parser.parse_args()
    for group in (DEVELOPMENT, CHALLENGE, TRANSFER, AUDIT):
        evaluate(group)
    if args.benchmark:
        for n in (1, 4):
            benchmark(DEVELOPMENT + CHALLENGE + TRANSFER + AUDIT, n)
