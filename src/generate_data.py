"""
Generate a fully SIMULATED dataset for "Lagoon Diagnostics", a fictional
multi-site diagnostics chain in Lagos, Nigeria.

No real patient or company data is used. Every row is produced by the random
processes below (fixed seed, so the output is reproducible).

Product changes built into the simulation:
  * 2024-03-01 to 2024-04-14  Checkout A/B test (guest checkout + pay-at-clinic
                              + WhatsApp button on the cart page), randomised
                              by device at checkout start.
  * 2024-04-15                Checkout redesign rolled out to everyone.
  * 2024-06-01                Automated WhatsApp/SMS pre-test preparation
                              reminders (24h and 12h before appointment).
  * 2024-08-01                Zone-based batch scheduling + standby
                              phlebotomists for home collection on Lagos Island.

Run:  python src/generate_data.py
Out:  data/lagoon_diagnostics.duckdb
"""

from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

SEED = 42
START = pd.Timestamp("2023-06-01")
END = pd.Timestamp("2024-12-31 23:59:59")

CHECKOUT_TEST_START = pd.Timestamp("2024-03-01")
CHECKOUT_TEST_END = pd.Timestamp("2024-04-15")  # exclusive; rollout from here
REMINDERS_LAUNCH = pd.Timestamp("2024-06-01")
ZONE_BATCH_LAUNCH = pd.Timestamp("2024-08-01")

OUT_DIR = Path(__file__).resolve().parent.parent / "data"
DB_PATH = OUT_DIR / "lagoon_diagnostics.duckdb"

rng = np.random.default_rng(SEED)

# ---------------------------------------------------------------------------
# Reference data
# ---------------------------------------------------------------------------
TESTS = pd.DataFrame(
    [
        # test_id, name, category, price_ngn, requires_fasting, prep_note
        ("T01", "Full Blood Count", "Pathology", 8000, False, None),
        ("T02", "Fasting Blood Sugar", "Pathology", 4000, True, "10-12h fast"),
        ("T03", "Lipid Profile", "Pathology", 12000, True, "10-12h fast"),
        ("T04", "HbA1c", "Pathology", 15000, False, None),
        ("T05", "Liver Function Test", "Pathology", 12000, False, None),
        ("T06", "Kidney Function (E/U/Cr)", "Pathology", 12000, False, None),
        ("T07", "Malaria Parasite", "Pathology", 3000, False, None),
        ("T08", "Widal Test", "Pathology", 4000, False, None),
        ("T09", "Thyroid Function Panel", "Pathology", 25000, False, None),
        ("T10", "PSA", "Pathology", 15000, False, None),
        ("T11", "Urinalysis", "Pathology", 3000, False, None),
        ("T12", "Pelvic Ultrasound", "Radiology", 20000, False, "Full bladder"),
        ("T13", "Abdominal Ultrasound", "Radiology", 25000, True, "6-8h fast"),
        ("T14", "Chest X-ray", "Radiology", 15000, False, None),
        ("T15", "Mammogram", "Radiology", 40000, False, None),
        ("T16", "CT Scan", "Radiology", 150000, False, None),
        ("T17", "MRI Brain", "Radiology", 180000, False, None),
        ("T18", "ECG", "Cardiology", 15000, False, None),
        ("T19", "Echocardiogram", "Cardiology", 45000, False, None),
        ("T20", "Basic Wellness Package", "Package", 35000, True, "10-12h fast"),
        ("T21", "Executive Wellness Package", "Package", 120000, True, "10-12h fast"),
        ("T22", "Diabetes Monitoring Package", "Package", 25000, True, "10-12h fast"),
        ("T23", "COVID-19 PCR (Travel)", "Pathology", 50000, False, None),
    ],
    columns=["test_id", "test_name", "category", "price_ngn", "requires_fasting", "prep_note"],
)
TEST_IDX = {t: i for i, t in enumerate(TESTS.test_id)}

SEGMENT_TESTS = {
    "acute": {"T07": 18, "T08": 10, "T01": 20, "T11": 8, "T05": 6, "T06": 6,
              "T14": 7, "T13": 5, "T12": 7, "T16": 3, "T17": 3, "T18": 7},
    "chronic": {"T04": 22, "T02": 18, "T03": 18, "T22": 16, "T06": 10,
                "T09": 8, "T19": 4, "T18": 4},
    "wellness": {"T20": 35, "T21": 12, "T03": 15, "T10": 10, "T15": 10,
                 "T09": 8, "T01": 10},
    "travel": {"T23": 1},
}
# Chance of coming back at all, and typical days between visits.
SEGMENT_REPEAT = {"acute": (0.14, 120), "chronic": (0.52, 90),
                  "wellness": (0.30, 180), "travel": (0.04, 200)}

BRANCHES_BY_CITY = {
    "Lagos": (["Ikeja (Main)", "Ikeja Annex", "Lekki", "Victoria Island", "Surulere"],
              [0.32, 0.14, 0.22, 0.17, 0.15]),
    "Ibadan": (["Ibadan - Bodija"], [1.0]),
    "Enugu": (["Enugu - GRA"], [1.0]),
}
ZONES_BY_CITY = {
    "Lagos": (["Lekki Phase 1", "Victoria Island", "Ikoyi", "Ajah",
               "Ikeja GRA", "Surulere", "Yaba"],
              [0.25, 0.16, 0.14, 0.07, 0.19, 0.12, 0.07]),
    "Ibadan": (["Bodija"], [1.0]),
    "Enugu": (["Enugu GRA"], [1.0]),
}
LAGOS_ISLAND = {"Lekki Phase 1", "Victoria Island", "Ikoyi", "Ajah"}


def choice(options, weights, size):
    w = np.asarray(weights, dtype=float)
    return rng.choice(np.asarray(options, dtype=object), size=size, p=w / w.sum())


def month_progress(ts):
    """0 at START, 1 at END."""
    return ((ts - START) / (END - START)).clip(0, 1)


def travel_share(ts):
    """Travel PCR demand fades out as COVID travel requirements end (2023)."""
    return np.clip(0.07 * (1 - (ts - START).dt.days / 120), 0, None)


# ---------------------------------------------------------------------------
# Patients (created as bookings happen)
# ---------------------------------------------------------------------------
patients = []
_patient_count = 0


def new_patients(n, created_at, segment):
    global _patient_count
    start_id = _patient_count + 1
    _patient_count += n
    city = choice(["Lagos", "Ibadan", "Enugu"], [0.85, 0.08, 0.07], n)
    df = pd.DataFrame({
        "patient_id": [f"P{start_id + i:06d}" for i in range(n)],
        "created_at": created_at,
        "segment": segment,
        "age_band": choice(["18-29", "30-44", "45-59", "60+"], [0.22, 0.38, 0.27, 0.13], n),
        "sex": choice(["F", "M"], [0.56, 0.44], n),
        "city": city,
        "hmo_member": rng.random(n) < 0.30,
    })
    patients.append(df)
    return df


# ---------------------------------------------------------------------------
# 1. Website sessions and funnel events
# ---------------------------------------------------------------------------
print("Simulating website sessions...")
days = pd.date_range(START.normalize(), END.normalize(), freq="D")
dprog = month_progress(pd.Series(days)).to_numpy()
weekday_factor = np.array([1.15, 1.10, 1.05, 1.05, 1.0, 0.85, 0.75])[days.day_of_week]
holiday_factor = np.where((days.month == 12) & (days.day >= 20), 0.80, 1.0)
daily_mean = (26000 + 8000 * dprog) / 30.4 * weekday_factor * holiday_factor
n_per_day = rng.poisson(daily_mean)

hour_w = np.array([1, 1, 1, 1, 1, 2, 5, 8, 10, 11, 11, 10, 9, 9, 9, 9, 9, 10, 11, 11, 9, 7, 4, 2], float)
sess_day = np.repeat(days.to_numpy(), n_per_day)
n_sess = len(sess_day)
sess_hour = rng.choice(24, size=n_sess, p=hour_w / hour_w.sum())
started_at = (pd.to_datetime(sess_day) + pd.to_timedelta(sess_hour, "h")
              + pd.to_timedelta(rng.integers(0, 3600, n_sess), "s"))
order = np.argsort(started_at.to_numpy(), kind="stable")
started_at = pd.Series(started_at.to_numpy()[order])

# Devices: ~68% of sessions are new devices, the rest are returning visitors.
is_new = rng.random(n_sess) < 0.68
is_new[0] = True
device = np.empty(n_sess, dtype=np.int64)
next_id = 0
u = rng.random(n_sess)
for i in range(n_sess):
    if is_new[i]:
        device[i] = next_id
        next_id += 1
    else:
        device[i] = device[int(u[i] * i)]
n_devices = next_id
device_segment = choice(["acute", "chronic", "wellness"], [0.50, 0.22, 0.28], n_devices)
device_type = choice(["mobile", "desktop"], [0.78, 0.22], n_devices)
device_city = choice(["Lagos", "Ibadan", "Enugu"], [0.85, 0.08, 0.07], n_devices)

sessions = pd.DataFrame({
    "session_id": [f"S{i + 1:07d}" for i in range(n_sess)],
    "device_id": [f"D{d:07d}" for d in device],
    "started_at": started_at,
    "device_type": device_type[device],
    "traffic_source": choice(["organic_search", "instagram", "google_ads", "direct", "referral"],
                             [0.36, 0.22, 0.18, 0.16, 0.08], n_sess),
})
seg = device_segment[device].copy()
ts = sessions.started_at
travel = rng.random(n_sess) < travel_share(ts).to_numpy()
seg[travel] = "travel"

# Funnel
viewed = rng.random(n_sess) < 0.48
carted = viewed & (rng.random(n_sess) < 0.30)
checkout = carted & (rng.random(n_sess) < 0.85)

in_test = ((ts >= CHECKOUT_TEST_START) & (ts < CHECKOUT_TEST_END)).to_numpy()
after_test = (ts >= CHECKOUT_TEST_END).to_numpy()
# Stable 50/50 split by device id (like hashing a user id in a real tool).
device_arm = np.where(rng.random(n_devices) < 0.5, "control", "variant")
arm = np.where(in_test, device_arm[device], np.where(after_test, "rolled_out", "pre_test"))
new_checkout = (arm == "variant") | (arm == "rolled_out")

is_mobile = sessions.device_type.to_numpy() == "mobile"
p_complete = np.where(new_checkout, 0.52, 0.40) + np.where(is_mobile, -0.02, 0.07)
completed = checkout & (rng.random(n_sess) < p_complete)
payment_failed = checkout & ~completed & (rng.random(n_sess) < 0.22)
wa_click = checkout & ~completed & new_checkout & (rng.random(n_sess) < 0.16)

# Viewed test per session (drawn from the visitor's intent segment)
viewed_test = np.empty(n_sess, dtype=object)
for s, weights in SEGMENT_TESTS.items():
    m = seg == s
    viewed_test[m] = choice(list(weights), list(weights.values()), m.sum())


def add_seconds(base, lo, hi, n):
    return base + pd.to_timedelta(rng.integers(lo, hi, n), "s")


# Build the event log
ev = []
t0 = sessions.started_at
ev.append(pd.DataFrame({"session_id": sessions.session_id, "event_time": t0,
                        "event_name": "session_started", "test_id": None, "variant": None}))
t_view = add_seconds(t0, 5, 120, n_sess)
t_cart = add_seconds(t_view, 20, 300, n_sess)
t_chk = add_seconds(t_cart, 10, 240, n_sess)
t_end = add_seconds(t_chk, 30, 600, n_sess)
for mask, t, name, tid, var in [
    (viewed, t_view, "test_viewed", viewed_test, None),
    (carted, t_cart, "added_to_cart", viewed_test, None),
    (checkout, t_chk, "checkout_started", None, arm),
    (payment_failed, t_end - pd.Timedelta(seconds=20), "payment_failed", None, None),
    (wa_click, t_end, "whatsapp_button_clicked", None, None),
    (completed, t_end, "booking_completed", None, None),
]:
    ev.append(pd.DataFrame({
        "session_id": sessions.session_id[mask].to_numpy(),
        "event_time": t[mask].to_numpy(),
        "event_name": name,
        "test_id": None if tid is None else tid[mask],
        "variant": None if var is None else var[mask],
    }))
web_events = pd.concat(ev, ignore_index=True)
web_events = web_events.merge(sessions[["session_id", "device_id"]], on="session_id")

experiment_assignments = (
    web_events[(web_events.event_name == "checkout_started")
               & web_events.variant.isin(["control", "variant"])]
    .sort_values("event_time")
    .groupby("device_id", as_index=False)
    .first()[["device_id", "variant", "event_time"]]
    .rename(columns={"event_time": "assigned_at"})
    .assign(experiment="checkout_redesign_2024")
)

# ---------------------------------------------------------------------------
# 2. Booking "seeds": the first booking of each new patient
# ---------------------------------------------------------------------------
print("Simulating bookings...")
seeds = []

# 2a. Web bookings: one patient per converting device
conv = np.flatnonzero(completed)
conv_dev = device[conv]
first_conv = ~pd.Series(conv_dev).duplicated().to_numpy()
pat_for_device = {}
web_new = new_patients(int(first_conv.sum()), t_end.iloc[conv[first_conv]].to_numpy(),
                       seg[conv[first_conv]])
web_new["city"] = device_city[conv_dev[first_conv]]
for d, pid in zip(conv_dev[first_conv], web_new.patient_id):
    pat_for_device[d] = pid
pay_new = choice(["card", "bank_transfer", "pay_at_clinic"], [0.45, 0.20, 0.35], len(conv))
pay_old = choice(["card", "bank_transfer"], [0.68, 0.32], len(conv))
seeds.append(pd.DataFrame({
    "patient_id": [pat_for_device[d] for d in conv_dev],
    "channel": "web",
    "booked_at": t_end.iloc[conv].to_numpy(),
    "first_test": viewed_test[conv],
    "payment_method": np.where(new_checkout[conv], pay_new, pay_old),
    "session_id": sessions.session_id.iloc[conv].to_numpy(),
}))

# 2b. WhatsApp bookings that came from the cart-page WhatsApp button
wa = np.flatnonzero(wa_click & (rng.random(n_sess) < 0.55))
wa_new = new_patients(len(wa), (t_end.iloc[wa] + pd.to_timedelta(rng.integers(600, 172800, len(wa)), "s")).to_numpy(),
                      seg[wa])
seeds.append(pd.DataFrame({
    "patient_id": wa_new.patient_id, "channel": "whatsapp", "booked_at": wa_new.created_at,
    "first_test": viewed_test[wa], "payment_method": None, "session_id": None,
}))

# 2c. WhatsApp, phone and walk-in bookings from new patients
for channel, lo, hi in [("whatsapp", 520, 760), ("phone", 320, 300), ("walk_in", 2500, 3100)]:
    n_day = rng.poisson((lo + (hi - lo) * dprog) / 30.4 * weekday_factor * holiday_factor)
    d = np.repeat(days.to_numpy(), n_day)
    hrs = rng.integers(7, 18, len(d)) if channel == "walk_in" else rng.choice(24, len(d), p=hour_w / hour_w.sum())
    booked = pd.Series(pd.to_datetime(d) + pd.to_timedelta(hrs, "h") + pd.to_timedelta(rng.integers(0, 3600, len(d)), "s"))
    s = choice(["acute", "chronic", "wellness"], [0.52, 0.20, 0.28], len(d))
    s[rng.random(len(d)) < travel_share(booked).to_numpy() * (2.0 if channel == "walk_in" else 1.0)] = "travel"
    p = new_patients(len(d), booked.to_numpy(), s)
    seeds.append(pd.DataFrame({
        "patient_id": p.patient_id, "channel": channel, "booked_at": booked,
        "first_test": None, "payment_method": None, "session_id": None,
    }))

patients_df = pd.concat(patients, ignore_index=True)
PAT = patients_df.set_index("patient_id")


# ---------------------------------------------------------------------------
# 3. Turn seeds into full bookings (items, appointment, outcome, home visit)
# ---------------------------------------------------------------------------
def build_bookings(sd: pd.DataFrame) -> pd.DataFrame:
    sd = sd.reset_index(drop=True).copy()
    n = len(sd)
    info = PAT.loc[sd.patient_id]
    sd["segment"] = info.segment.to_numpy()
    sd["city"] = info.city.to_numpy()
    sd["hmo_member"] = info.hmo_member.to_numpy()
    sd["age_band"] = info.age_band.to_numpy()
    sd["booked_at"] = pd.to_datetime(sd.booked_at)

    # First test
    ft = sd.first_test.to_numpy(dtype=object).copy()
    for s, weights in SEGMENT_TESTS.items():
        m = (sd.segment.to_numpy() == s) & pd.isna(ft)
        ft[m] = choice(list(weights), list(weights.values()), m.sum())
    sd["first_test"] = ft

    walk = sd.channel.to_numpy() == "walk_in"
    # Home collection only for scheduled bookings; never for imaging.
    cat = TESTS.category.to_numpy()[[TEST_IDX[t] for t in ft]]
    p_home = np.select([sd.channel == "web", sd.channel == "whatsapp", sd.channel == "phone"],
                       [0.11, 0.21, 0.16], 0.0)
    p_home = np.where(np.isin(cat, ["Radiology", "Cardiology"]), 0, p_home)
    if "prefer_home" in sd:
        p_home = np.where(sd.prefer_home.fillna(False).to_numpy(), np.where(p_home > 0, 0.55, 0), p_home)
    home = rng.random(n) < p_home
    sd["service_type"] = np.where(home, "home_collection", "in_clinic")

    # Location
    branch = np.empty(n, dtype=object)
    zone = np.full(n, None, dtype=object)
    for c, (opts, w) in BRANCHES_BY_CITY.items():
        m = sd.city.to_numpy() == c
        branch[m] = choice(opts, w, m.sum())
        zopts, zw = ZONES_BY_CITY[c]
        mh = m & home
        zone[mh] = choice(zopts, zw, mh.sum())
    sd["branch"] = np.where(home, None, branch)
    sd["home_zone"] = zone

    # Appointment time
    lead = np.where(walk, 0, choice([0, 1, 2, 3, 5, 7, 10, 14], [0.22, 0.33, 0.15, 0.10, 0.08, 0.06, 0.04, 0.02], n))
    fasting_first = TESTS.requires_fasting.to_numpy()[[TEST_IDX[t] for t in ft]]
    morning = fasting_first | home
    appt_min = np.where(morning, rng.integers(7 * 60, 10 * 60 + 30, n), rng.integers(8 * 60, 17 * 60, n))
    appt = sd.booked_at.dt.normalize() + pd.to_timedelta(lead, "D") + pd.to_timedelta(appt_min, "m")
    same_day_past = (~walk) & (appt <= sd.booked_at + pd.Timedelta(hours=2))
    appt = appt.where(~same_day_past, appt + pd.Timedelta(days=1))
    sd["appointment_at"] = appt.where(~walk, sd.booked_at)
    sd["lead_days"] = (sd.appointment_at.dt.normalize() - sd.booked_at.dt.normalize()).dt.days

    # Payment method for non-web channels
    pm = sd.payment_method.to_numpy(dtype=object).copy()
    need = pd.isna(pm)
    pm[need] = np.where(sd.hmo_member.to_numpy()[need] & (rng.random(need.sum()) < 0.6), "hmo",
                        choice(["pay_at_clinic", "bank_transfer", "card"], [0.6, 0.25, 0.15], need.sum()))
    sd["payment_method"] = pm

    # Reminders (scheduled bookings, at least 12h ahead, after launch)
    hours_ahead = (sd.appointment_at - sd.booked_at).dt.total_seconds() / 3600
    sd["reminder_sent"] = (~walk) & (sd.appointment_at >= REMINDERS_LAUNCH) & (hours_ahead >= 12)

    # Outcome
    prog = month_progress(sd.appointment_at).to_numpy()
    dec = (sd.appointment_at.dt.month == 12).to_numpy()
    p_noshow = (0.12 + 0.012 * np.minimum(sd.lead_days.to_numpy(), 10)
                + np.where(sd.payment_method.to_numpy() == "pay_at_clinic", 0.06, 0)
                + np.where(dec, 0.03, 0) - 0.01 * prog)
    p_noshow = np.where(sd.reminder_sent, p_noshow * 0.78, p_noshow)
    p_noshow = np.where(walk, 0, p_noshow)
    r = rng.random(n)
    status = np.where(r < 0.03 * (~walk), "cancelled", np.where(r < 0.03 * (~walk) + p_noshow, "no_show", "attended"))
    sd["status"] = status
    sd["attended_at"] = sd.appointment_at.where(status == "attended")
    return sd


def build_items(bk: pd.DataFrame) -> pd.DataFrame:
    rows = [pd.DataFrame({"booking_id": bk.booking_id, "test_id": bk.first_test})]
    extra = (rng.random(len(bk)) < 0.35) & (bk.segment != "travel").to_numpy()
    eb = bk[extra]
    for s, weights in SEGMENT_TESTS.items():
        m = (eb.segment == s).to_numpy()
        if m.sum():
            rows.append(pd.DataFrame({"booking_id": eb.booking_id[m],
                                      "test_id": choice(list(weights), list(weights.values()), m.sum())}))
    items = pd.concat(rows).drop_duplicates()
    items = items.merge(TESTS[["test_id", "price_ngn"]], on="test_id")
    return items


def build_home(bk: pd.DataFrame) -> pd.DataFrame:
    h = bk[(bk.service_type == "home_collection") & (bk.status != "cancelled")].copy()
    batch = h.home_zone.isin(LAGOS_ISLAND) & (h.appointment_at >= ZONE_BATCH_LAUNCH)
    h["dispatch_model"] = np.where(batch, "zone_batch", "first_come_first_served")
    peak = h.appointment_at.dt.hour < 11
    mean_min = np.where(batch, 60, np.where(h.home_zone.isin(LAGOS_ISLAND), 97, 90)) + np.where(peak & ~batch, 6, 0)
    sigma = 0.55
    minutes = rng.lognormal(np.log(mean_min) - sigma ** 2 / 2, sigma)
    h["dispatched_at"] = h.appointment_at - pd.Timedelta(minutes=45)
    h["arrived_at"] = h.dispatched_at + pd.to_timedelta(np.round(minutes), "m")
    h["dispatch_to_arrival_min"] = np.round(minutes).astype(int)
    h["on_time"] = h.dispatch_to_arrival_min <= 110
    return h[["booking_id", "home_zone", "dispatch_model", "dispatched_at", "arrived_at",
              "dispatch_to_arrival_min", "on_time"]]


def spawn_repeats(bk: pd.DataFrame, home: pd.DataFrame) -> pd.DataFrame:
    a = bk[bk.status == "attended"].merge(home[["booking_id", "dispatch_model", "on_time"]],
                                          on="booking_id", how="left")
    p = a.segment.map(lambda s: SEGMENT_REPEAT[s][0]).to_numpy()
    gap = a.segment.map(lambda s: SEGMENT_REPEAT[s][1]).to_numpy()
    p = np.where(a.dispatch_model == "zone_batch", p * 1.12, p)
    p = np.where(a.on_time.eq(False), p * 0.85, p)
    go = rng.random(len(a)) < p
    a = a[go]
    gap = gap[go]
    nxt = a.attended_at + pd.to_timedelta(rng.gamma(4, gap / 4), "D")
    a = a.assign(booked_at=nxt)[nxt <= END]
    was_home = (a.service_type == "home_collection").to_numpy()
    ch = choice(["whatsapp", "phone", "walk_in"], [0.45, 0.20, 0.35], len(a))
    ch = np.where(was_home & (ch == "walk_in"), "whatsapp", ch)
    return pd.DataFrame({
        "patient_id": a.patient_id.to_numpy(), "channel": ch, "booked_at": a.booked_at.to_numpy(),
        "first_test": None, "payment_method": None, "session_id": None, "prefer_home": was_home,
    })


all_bookings, all_home = [], []
gen = pd.concat(seeds, ignore_index=True)
gen["prefer_home"] = False
next_booking = 1
for generation in range(12):
    if gen.empty:
        break
    bk = build_bookings(gen)
    bk["booking_id"] = [f"B{next_booking + i:07d}" for i in range(len(bk))]
    next_booking += len(bk)
    hm = build_home(bk)
    all_bookings.append(bk)
    all_home.append(hm)
    gen = spawn_repeats(bk, hm)
    print(f"  generation {generation}: {len(bk):,} bookings, {len(gen):,} repeats spawned")

bookings = pd.concat(all_bookings, ignore_index=True)
home_collections = pd.concat(all_home, ignore_index=True)
items = build_items(bookings)

# Fasting preparation failures (only for attended, scheduled, fasting bookings)
fast_ids = set(items.merge(TESTS[TESTS.requires_fasting], on="test_id").booking_id)
bookings["fasting_required"] = bookings.booking_id.isin(fast_ids)
prog = month_progress(bookings.appointment_at).to_numpy()
p_fail = 0.112 - 0.006 * prog                      # slow background improvement
p_fail = np.where(bookings.reminder_sent, p_fail * 0.58, p_fail)
eligible = (bookings.fasting_required & (bookings.status == "attended")
            & (bookings.channel != "walk_in")).to_numpy()
bookings["fasting_failed"] = eligible & (rng.random(len(bookings)) < p_fail)

totals = items.groupby("booking_id").price_ngn.sum().rename("total_ngn")
bookings = bookings.merge(totals, on="booking_id", how="left")

# ---------------------------------------------------------------------------
# 4. Results delivery
# ---------------------------------------------------------------------------
res = bookings[(bookings.status == "attended") & ~bookings.fasting_failed].copy()
res = res.merge(items.groupby("booking_id").test_id.first().rename("main_test"), on="booking_id")
cat = res.main_test.map(TESTS.set_index("test_id").category)
tat_mean = cat.map({"Pathology": 18, "Radiology": 6, "Cardiology": 4, "Package": 30}).to_numpy()
tat_mean = np.where(res.main_test == "T23", 24, tat_mean)
tat_h = rng.lognormal(np.log(tat_mean) - 0.18, 0.6)
res["released_at"] = res.attended_at + pd.to_timedelta(tat_h * 60, "m").round("min")
p_online = (0.72 + 0.10 * month_progress(res.released_at).to_numpy()
            - np.where(res.age_band == "60+", 0.28, 0)
            - np.where(res.hmo_member, 0.12, 0)
            - np.where(res.segment == "travel", 0.35, 0))
online = rng.random(len(res)) < np.clip(p_online, 0.05, 0.95)
res["delivery_channel"] = np.where(online, choice(["portal", "whatsapp_link", "email"], [0.35, 0.50, 0.15], len(res)),
                                   "hard_copy")
delay_h = np.where(online, rng.exponential(5, len(res)), rng.exponential(30, len(res)))
res["first_accessed_at"] = res.released_at + pd.to_timedelta(delay_h * 60, "m").round("min")
results = res[["booking_id", "released_at", "delivery_channel", "first_accessed_at"]]

# ---------------------------------------------------------------------------
# 5. Write to DuckDB
# ---------------------------------------------------------------------------
bookings_out = bookings[[
    "booking_id", "patient_id", "channel", "session_id", "booked_at", "appointment_at", "lead_days",
    "service_type", "branch", "home_zone", "payment_method", "total_ngn", "fasting_required",
    "reminder_sent", "status", "fasting_failed",
]].sort_values("booked_at")
sessions_out = sessions.assign(
    patient_id=sessions.device_id.map({f"D{d:07d}": p for d, p in pat_for_device.items()}))

OUT_DIR.mkdir(exist_ok=True)
if DB_PATH.exists():
    DB_PATH.unlink()
con = duckdb.connect(str(DB_PATH))
for name, df in {
    "tests": TESTS,
    "patients": patients_df,
    "web_sessions": sessions_out,
    "web_events": web_events[["session_id", "device_id", "event_time", "event_name", "test_id", "variant"]],
    "experiment_assignments": experiment_assignments[["experiment", "device_id", "variant", "assigned_at"]],
    "bookings": bookings_out,
    "booking_items": items,
    "home_collections": home_collections,
    "results": results,
}.items():
    con.register("tmp_df", df)
    con.execute(f"CREATE TABLE {name} AS SELECT * FROM tmp_df")
    con.unregister("tmp_df")
    print(f"  {name:<24} {len(df):>9,} rows")
con.close()
print(f"Wrote {DB_PATH}")
