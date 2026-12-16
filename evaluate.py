"""Small, deliberately transparent smoke benchmark. Run python evaluate.py."""

from rag.indexer import fingerprint, load_store
from rag.retrieve import search

CASES = [
    ("CBC and WBC count", "Complete blood count"),
    ("What does TSH mean?", "TSH and thyroid"),
    ("HbA1c 5.4%", "Hemoglobin A1C"),
    ("What is my average glucose over several months?", "Hemoglobin A1C"),
    ("My white cell count and platelets", "Complete blood count"),
    ("Why are reference ranges different?", "Lab reference ranges"),
    ("headache and fatigue", "section 1"),
    ("cough and fever", "section 1"),
    ("What is an ECG?", "section 3"),
    ("shortness of breath", "section 1"),
    ("How do I cook pasta?", None),
    ("How do I reset my password?", None),
    ("What's the weather in Mumbai?", None),
    ("PSA prostate screening", None),
    ("What is the capital of Peru?", None),
]


# Four prompts per target. The development set is not a held-out clinical study.
GROUPS = {
    "Complete blood count": ["CBC", "Explain hematocrit", "Hgb 14 g/dL", "PLT and WBC"],
    "TSH and thyroid": [
        "TSH",
        "thyroid stimulating hormone",
        "thyroid function",
        "TSH 2.5 mIU/L",
    ],
    "Hemoglobin A1C": [
        "glycated hemoglobin",
        "HbA1c",
        "average glucose",
        "A1C 5.5 percent",
    ],
    "Lab reference": [
        "reference interval",
        "reference ranges",
        "ranges vary between labs",
        "comparison limits",
    ],
    "Headache –": [
        "headache",
        "cephalalgia",
        "headache stress",
        "migraine and headache",
    ],
    "Fever –": ["fever", "pyrexia", "fever and chills", "viral fever"],
    "Fatigue –": ["fatigue", "tiredness", "chronic fatigue", "tiredness and anemia"],
    "Cough –": ["cough", "cough allergies", "cough with asthma", "persistent cough"],
    "Chest Pain –": [
        "chest pain",
        "chest pain and anxiety",
        "pain in chest",
        "chest pain GERD",
    ],
    "Shortness of Breath –": [
        "shortness of breath",
        "dyspnea",
        "dyspnoea",
        "shortness of breath asthma",
    ],
    "Abdominal Pain –": [
        "abdominal pain",
        "pain in abdomen",
        "abdominal pain gastritis",
        "abdominal pain and gallstones",
    ],
    "ECG –": ["ECG", "EKG", "ECG cardiac", "ECG test"],
    "CBC Blood Test –": [
        "CBC anemia",
        "CBC infection",
        "CBC test for anemia",
        "CBC and infection",
    ],
    "Chest X-Ray –": ["chest x-ray", "x-ray TB", "lung x-ray", "chest x-ray pneumonia"],
    "Blood Sugar Test –": [
        "blood sugar test",
        "diabetes test",
        "blood sugar diabetes",
        "diagnosing diabetes",
    ],
    "Thyroid Test": [
        "thyroid test T4",
        "thyroid and weight gain",
        "T3 T4 fatigue",
        "TSH weight loss",
    ],
}
NEGATIVE = [
    "password reset",
    "airline tickets",
    "French translation",
    "python dictionary",
    "reset router",
    "how to buy a car",
    "movie reviews",
    "coffee recipe",
    "weather today",
    "chess tactics",
    "solar eclipse",
    "print a spreadsheet",
    "train to Delhi",
    "boil water",
    "dog grooming",
    "travel insurance",
    "deploy app",
    "reorder supplies",
    "appointment hours",
    "shipping address",
    "PSA prostate screening",
    "serum creatinine",
    "LDL cholesterol",
    "ALT liver enzyme",
    "MRI knee",
    "vitamin D",
    "uric acid",
    "serum sodium",
    "insulin dose",
    "kidney ultrasound",
    "warfarin interaction",
    "pancreatic enzymes",
    "cataract surgery",
    "dental braces",
    "ankle fracture",
    "vaccine schedule",
]
SET = [(query, label) for label, queries in GROUPS.items() for query in queries] + [
    (q, None) for q in NEGATIVE
]


def benchmark(store, cases, mode):
    positive = hits = negatives = correct_empty = reciprocal = 0
    misses = []
    for query, label in cases:
        results = search(store, query, k=3, mode=mode)
        if label:
            positive += 1
            rank = next(
                (
                    i
                    for i, h in enumerate(results, 1)
                    if label in (h.passage.source + " " + h.passage.text)
                ),
                0,
            )
            if rank:
                hits += 1
                reciprocal += 1 / rank
            else:
                misses.append(query)
        else:
            negatives += 1
            correct_empty += not results
            if results:
                misses.append(query)
    summary = f"{mode:8} | Hit@3 {hits}/{positive} | MRR@3 {reciprocal / positive:.3f} | No-match {correct_empty}/{negatives}"
    print(summary)
    if misses:
        print("Misses:", ", ".join(misses))
    return hits, correct_empty


def evaluate():
    store = load_store(fingerprint())
    print("Original smoke test")
    benchmark(store, CASES, "hybrid")
    print("Expanded development set", len(SET))
    for mode in ("legacy", "bm25", "dense", "hybrid"):
        benchmark(store, SET, mode)


if __name__ == "__main__":
    evaluate()
