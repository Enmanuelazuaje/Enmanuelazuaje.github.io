"""DRF serializers — the API contract.

This is the Django/DRF counterpart to the FastAPI project's schemas.py.
Where Pydantic validates from type hints on a plain class, DRF validates
through a Serializer that's explicitly bound to a model (ModelSerializer) or
fully manual (Serializer).

Same principle carried over from the FastAPI project: shape and type
validation lives here; rules that depend on other data (like the fee
requirement) live in validate(), which is DRF's equivalent of a Pydantic
model_validator — cross-field rules that need more than one field at once.
"""

from rest_framework import serializers

from recruiting.models import Recruiter, Vacancy, VacancyStatus


class RecruiterSerializer(serializers.ModelSerializer):
    class Meta:
        model = Recruiter
        fields = ["recruiter_id", "recruiter_name", "team", "country"]


class VacancySerializer(serializers.ModelSerializer):
    days_to_fill = serializers.IntegerField(read_only=True)

    # Source systems are inconsistent about casing — 'Filled', ' FILLED ',
    # 'filled' should all be accepted. CharField's built-in choices validation
    # is case-sensitive, so normalising happens explicitly, same as the
    # field_validator in the FastAPI project's Pydantic schema.
    status = serializers.ChoiceField(choices=VacancyStatus.choices)

    class Meta:
        model = Vacancy
        fields = [
            "vacancy_id",
            "client_name",
            "role_title",
            "status",
            "recruiter",
            "opened_date",
            "filled_date",
            "monthly_fee_usd",
            "days_to_fill",
        ]

    def to_internal_value(self, data):
        # data.dict() rather than dict(data): incoming form/multipart data
        # is a QueryDict, and dict(a_querydict) is a real trap — Python's
        # dict() constructor bypasses QueryDict's __getitem__ override for
        # dict subclasses and copies the internal storage directly, which is
        # a list per key (QueryDict supports repeated form fields). The
        # result is every field silently wrapped in a single-element list:
        # {"status": ["  FILLED  "]} instead of {"status": "  FILLED  "} —
        # which then fails choice validation with no obvious reason why.
        # QueryDict.dict() is the API built specifically to avoid this.
        # JSON-posted data is already a plain dict, where dict(data) is a
        # correct no-op — hasattr(data, "dict") is what tells them apart.
        data = data.dict() if hasattr(data, "dict") else dict(data)
        if isinstance(data.get("status"), str):
            data["status"] = data["status"].strip().lower()
        return super().to_internal_value(data)

    def validate_monthly_fee_usd(self, value):
        if value is not None and value < 0:
            raise serializers.ValidationError("monthly_fee_usd cannot be negative")
        return value

    def validate(self, data):
        """Cross-field business rules — DRF's equivalent of a model_validator.

        The conditional fee rule, identical to the one in the FastAPI project
        and in the dbt test suite: a filled vacancy must carry a fee; an open
        or cancelled one legitimately has none. Kept as one rule defined once,
        the same discipline as the annual_contract_value macro in the dbt
        project — change the policy in one place, not three.
        """
        status = data.get("status", getattr(self.instance, "status", None))
        fee = data.get("monthly_fee_usd", getattr(self.instance, "monthly_fee_usd", None))

        if status == VacancyStatus.FILLED and fee is None:
            raise serializers.ValidationError(
                {"monthly_fee_usd": "a filled vacancy must carry a monthly fee"}
            )
        return data


class RecruiterPerformanceSerializer(serializers.Serializer):
    """Not a ModelSerializer — this shape doesn't map to one database row.

    It's a plain Serializer, DRF's tool for validating/shaping arbitrary data
    rather than a model instance. Equivalent to the FastAPI project's
    RecruiterPerformance Pydantic model, which is also not tied to an ORM row.

    Median is the headline metric, not average — a handful of hard-to-fill
    roles skews the mean and makes strong recruiters look slow. The average is
    included alongside so the two can be compared rather than argued about.
    """

    recruiter_id = serializers.CharField()
    recruiter_name = serializers.CharField()
    vacancies_assigned = serializers.IntegerField()
    vacancies_filled = serializers.IntegerField()
    fill_rate_pct = serializers.FloatField()
    median_days_to_fill = serializers.FloatField(allow_null=True)
    avg_days_to_fill = serializers.FloatField(allow_null=True)
    revenue_generated_usd = serializers.FloatField()
