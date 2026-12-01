"""Schemas for nutrition diary."""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, StrictInt, StrictStr


class MealLogBase(BaseModel):
    date: date
    meal_type: StrictStr = Field(..., pattern="^(breakfast|lunch|dinner|snack)$")
    product_name: StrictStr = Field(..., max_length=250)
    calories: float | None = None
    protein: float | None = None
    carbs: float | None = None
    fat: float | None = None
    portion_g: float | None = None
    off_barcode: StrictStr | None = Field(default=None, max_length=50)

    model_config = ConfigDict(from_attributes=True)


class MealLogCreate(MealLogBase):
    pass


class MealLogUpdate(MealLogBase):
    id: StrictInt


class MealLogRead(MealLogBase):
    id: StrictInt
    user_id: StrictInt
    created_at: datetime | None = None


class MealLogListResponse(BaseModel):
    total: StrictInt
    records: list[MealLogRead]


class OffSearchResult(BaseModel):
    barcode: StrictStr | None = None
    product_name: StrictStr | None = None
    brands: StrictStr | None = None
    calories_100g: float | None = None
    proteins_100g: float | None = None
    carbs_100g: float | None = None
    fat_100g: float | None = None
    image_url: StrictStr | None = None

    model_config = ConfigDict(extra="allow")


class FoodFavorite(BaseModel):
    """One repeat-food suggestion: the latest log row per product name.

    A view over the user's own meal logs — no extra table, so it stays in
    sync on every client automatically. Offline clients fall back to their
    local log history.
    """

    product_name: StrictStr
    calories: float | None = None
    protein: float | None = None
    carbs: float | None = None
    fat: float | None = None
    portion_g: float | None = None
    off_barcode: StrictStr | None = None
    last_logged: date | None = None
    times_logged: StrictInt = 0

    model_config = ConfigDict(from_attributes=True)


class NutritionSummary(BaseModel):
    date: date
    intake_calories: float
    intake_protein: float
    intake_carbs: float
    intake_fat: float
    burned_calories: float | None = None
    net_calories: float | None = None


class NutritionTrendPoint(BaseModel):
    """One day's intake totals (+ burned from activities) for the trend charts."""

    date: date
    calories: float = 0
    protein: float = 0
    carbs: float = 0
    fat: float = 0
    burned_calories: float | None = None


class NutritionTrend(BaseModel):
    """Aggregated per-day nutrition totals for an inclusive date range."""

    date_from: date
    date_to: date
    days: list[NutritionTrendPoint] = []


class WgerSettingsRead(BaseModel):
    wger_base_url: StrictStr | None = None
    wger_enabled: bool = False
    has_api_key: bool = False

    model_config = ConfigDict(from_attributes=True)


class WgerSettingsUpdate(BaseModel):
    wger_base_url: StrictStr | None = Field(default=None, max_length=500)
    wger_api_key: StrictStr | None = Field(default=None, max_length=512)
    wger_enabled: bool = False

    model_config = ConfigDict(from_attributes=True)


class WgerTestRequest(BaseModel):
    wger_base_url: StrictStr = Field(..., max_length=500)
    # Optional: falls back to the stored (Fernet-encrypted) key when omitted,
    # so the integration card can re-test without re-entering the token.
    wger_api_key: StrictStr | None = Field(default=None, max_length=512)


class AiChatMessage(BaseModel):
    """One turn of the stateless client-side chat history."""

    role: StrictStr = Field(..., pattern="^(user|assistant)$")
    content: StrictStr = Field(..., min_length=1, max_length=8000)


class AiChatRequest(BaseModel):
    messages: list[AiChatMessage] = Field(..., max_length=16)
    language: StrictStr | None = Field(default=None, max_length=35)


class AiChatReply(BaseModel):
    reply: StrictStr
    model: StrictStr | None = None


class AiStatusRead(BaseModel):
    """Whether the AI nutrition assistant is available for this user."""

    enabled: bool = False
    configured: bool = False
    model: StrictStr | None = None


class AiActivityCommentRequest(BaseModel):
    """Compact activity snapshot for server-side AI comment generation."""

    activity_name: StrictStr | None = Field(default=None, max_length=200)
    activity_type: StrictStr | None = Field(default=None, max_length=100)
    distance_km: float | None = None
    duration_min: float | None = None
    avg_pace_min_km: float | None = None
    avg_speed_kmh: float | None = None
    avg_hr: int | None = None
    max_hr: int | None = None
    total_ascent_m: float | None = None
    total_descent_m: float | None = None
    tss: float | None = None
    calories: int | None = None
    language: StrictStr | None = Field(default="ru", max_length=35)


class AiActivityCommentReply(BaseModel):
    reply: StrictStr
    model: StrictStr | None = None
