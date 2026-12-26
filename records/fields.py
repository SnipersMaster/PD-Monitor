"""The first set of fields, from the data dictionary, loaded by a migration.
Later changes are made in the administrator console, not here."""

DATE, TIME, INT, DEC, SIGNED, DUR, CHOICE, TEXT = (
    "date", "time", "integer", "decimal", "signed", "duration", "choice", "text",
)
LOOK = [["clear", "Clear", "صافٍ"], ["cloudy", "Cloudy", "عكر"], ["other", "Other", "أخرى"],
        ["not_checked", "Not checked", "لم يُفحص"]]
FORM = [["anhydrous", "Anhydrous", "لامائي"], ["monohydrate", "Monohydrate", "أحادي الهيدرات"],
        ["not_shown", "Not shown", "غير مذكور"]]
FLUID_IN = [["yes", "Yes", "نعم"], ["no", "No", "لا"], ["not_sure", "Not sure", "غير متأكد"]]


def bag(prefix):
    return [
        (f"{prefix}_solution_type", "Solution type", "نوع المحلول", TEXT, "", False),
        (f"{prefix}_concentration", "Concentration", "التركيز", DEC, "%", False),
        (f"{prefix}_concentration_form", "Concentration form", "شكل التركيز", CHOICE, "", False, FORM),
        (f"{prefix}_bag_volume", "Bag volume", "حجم الكيس", INT, "mL", False),
        (f"{prefix}_bag_expiry", "Bag expiry date", "تاريخ انتهاء الكيس", DATE, "", False),
    ]


# kind, part: (key, English, Arabic, type, unit, required, choices)
FIELDS = {
    ("apd", "main"): [
        ("apd_date", "Treatment date", "تاريخ العلاج", DATE, "", True),
        ("apd_start", "Start time", "وقت البدء", TIME, "", False),
        ("apd_end", "End time", "وقت الانتهاء", TIME, "", False),
        ("apd_duration", "Treatment duration", "مدة العلاج", DUR, "min", False),
        ("apd_cycles", "Number of cycles", "عدد الدورات", INT, "", False),
        ("apd_uf_total", "Total ultrafiltration", "إجمالي الترشيح الفائق", SIGNED, "mL", True),
        ("apd_alarms", "Alarms and error codes", "الإنذارات والرموز", TEXT, "", False),
        ("apd_initial_drain", "Initial drain", "التصريف الأولي", INT, "mL", False),
        ("apd_last_fill", "Last fill", "التعبئة الأخيرة", INT, "mL", False),
        ("apd_appearance", "Drained fluid", "السائل المُصرَّف", CHOICE, "", False, LOOK),
    ],
    ("apd", "cycle"): [
        ("cycle_fill_volume", "Fill volume", "حجم التعبئة", INT, "mL", False),
        ("cycle_dwell", "Dwell time", "مدة المكوث", DUR, "min", False),
        ("cycle_drain_volume", "Drain volume", "حجم التصريف", INT, "mL", False),
        ("cycle_uf", "Cycle ultrafiltration", "الترشيح الفائق للدورة", SIGNED, "mL", False),
    ],
    ("apd", "bag"): bag("apd"),
    ("capd", "main"): [("capd_date", "Date", "التاريخ", DATE, "", True)],
    ("capd", "exchange"): [
        ("capd_fill_time", "Fill time", "وقت التعبئة", TIME, "", False),
        ("capd_drain_time", "Drain time", "وقت التصريف", TIME, "", False),
        ("capd_fill_volume", "Fill volume", "حجم التعبئة", INT, "mL", True),
        ("capd_drain_volume", "Drain volume", "حجم التصريف", INT, "mL", True),
        ("capd_uf", "Ultrafiltration", "الترشيح الفائق", SIGNED, "mL", False),
        ("capd_appearance", "Drained fluid", "السائل المُصرَّف", CHOICE, "", False, LOOK),
        *bag("capd"),
    ],
    ("measurement", "main"): [
        ("measured_on", "Date", "التاريخ", DATE, "", True),
        ("measured_at", "Time", "الوقت", TIME, "", False),
        ("bp_systolic", "Systolic pressure", "الضغط العلوي", INT, "mmHg", False),
        ("bp_diastolic", "Diastolic pressure", "الضغط السفلي", INT, "mmHg", False),
        ("pulse_rate", "Pulse", "النبض", INT, "/min", False),
        ("body_weight", "Weight", "الوزن", DEC, "kg", False),
        ("weight_with_fluid", "Weighed with fluid in", "الوزن مع وجود السائل", CHOICE, "", False, FLUID_IN),
        ("body_temperature", "Temperature", "درجة الحرارة", DEC, "°C", False),
    ],
}


def rows():
    for (kind, part), fields in FIELDS.items():
        for key, english, arabic, type_, unit, required, *choices in fields:
            yield dict(kind=kind, part=part, key=key, label_en=english, label_ar=arabic, type=type_, unit=unit,
                       required=required, choices=choices[0] if choices else [])
