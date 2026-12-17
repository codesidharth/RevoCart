"""Phase-1 rule-based price formula (spec, Module 4). Pure Python: no DB, no Django."""

CONDITION = {"LIKE_NEW": 1.0, "EXCELLENT": 0.9, "GOOD": 0.75}
ACCESSORY = {"box": 0.01, "charger": 0.02, "bill": 0.02}  # share of MRP
DEFECT = {"screen": 0.15, "battery": 0.10, "camera": 0.08, "speaker": 0.05, "body": 0.04}


def estimate(mrp, age_months, condition, accessories=(), defects=()):
    age_decay = max(0.20, 0.80 * (0.985 ** age_months))
    price = mrp * age_decay * CONDITION[condition]
    price += mrp * sum(ACCESSORY[a] for a in set(accessories))
    price -= mrp * sum(DEFECT[d] for d in set(defects))
    price = max(price, mrp * 0.05)
    return {"estimate": round(price), "low": round(price * 0.93), "high": round(price * 1.07)}
