"""Every rule and setting the pipeline uses, in one place.

Change a number here and both the app and the command-line pipeline pick it up.
"""

# ---------------------------------------------------------------------------
# Input file: the weekly NLC comparison export (sheet "result")
# ---------------------------------------------------------------------------
REQUIRED_COLUMNS = [
    "DeliveryDate", "Skuid", "Sku", "SubCat",
    "Billedlot", "FK_NC_NLC", "FK_AGM_NLC",
]
OPTIONAL_COLUMNS = ["City", "FSN", "WeightUnit", "Orderlot", "Fulfilledlot", "Delta"]

# ---------------------------------------------------------------------------
# Cleaning
# ---------------------------------------------------------------------------
# 1. SubCat spellings to merge (old -> new)
SUBCAT_MERGE = {
    "Plants": "Plant",
    "organic": "Organic",
    "leaves": "Leaves",
    "Fruits-domestic": "Fruits-Domestic",
    "Exotic - Veg": "Exotic-Veg",
}

# 2. Blank SubCat filled by Skuid
SUBCAT_FILL = {
    111185: "Veg",       # Water Chestnut
    115798: "Flowers",   # Multicolor Rose
    115807: "Flowers",   # Son patti / Apta
    113633: "Flowers",   # Single red rose
}

# 3. A cost of this or less is not believable (the Rs 1 coriander rows)
MIN_BELIEVABLE_COST = 1.0

# 4 and 5. One-off fixes for the Oct-Dec 2026 file. A new file needs a
#    general wrong-price check instead (not in v1).
ONION_PREMIUM_MIN_AGM = 10.0          # AGM cost below this on "Onion ... Premium" = data error
APPLE_BOX_SKUID = 104397              # Apple Shimla small (Box of 10 Kg)
APPLE_BOX_FROM = "2026-11-24"         # likely pack-size mismatch from this date (to confirm)

# Reasons, in the order the rules are applied
REASON_NO_DATE = "No delivery date"
REASON_BLANK = "Blank cost"
REASON_LOW = "AGM cost Rs 1 or less"
REASON_NOT_BILLED = "Nothing billed (0 billed lots)"
REASON_ONION = "Onion premium: AGM cost below Rs 10 (data error)"
REASON_APPLE = "Apple shimla box from 24 Nov: likely pack-size mismatch, to confirm"

# ---------------------------------------------------------------------------
# Watch list (the "guardrails")
# ---------------------------------------------------------------------------
WINDOW_DAYS = 28        # look back this many days before the week starts
MIN_BILLED_DAYS = 14    # billed on at least this many of those days
MIN_GAP_PCT = 10.0      # gap above this
MIN_COSTLIER_PCT = 80.0 # costlier on at least this share of billed days
AT_PAR_BAND = 2.0       # +/- this is shown as "at par"

# ---------------------------------------------------------------------------
# Product groups (K-Means)
# ---------------------------------------------------------------------------
GROUP_MIN_DAYS = 30
GROUP_K = 4
GROUP_N_INIT = 10
GROUP_SEED = 0
GROUP_NAMES = [  # named by average gap, lowest first
    "A. Usually cheaper",
    "B. Mixed",
    "C. Steadily costlier",
    "D. Much costlier, jumps around",
]
NOT_ENOUGH_DATA = "Not enough data"

# ---------------------------------------------------------------------------
# Risk score (Random Forest)
# ---------------------------------------------------------------------------
RISK_TARGET_GAP = 2.0       # "more than 2% costlier next week"
RISK_TREES = 100
RISK_SEED = 0
RISK_TEST_WEEKS = 2         # weeks held back for the back-test
RISK_HIGH = 0.8
RISK_MEDIUM = 0.5
RISK_FEATURES = ["days_28", "gap_28", "swing_28", "costlier_pct_28", "gap_7"]
