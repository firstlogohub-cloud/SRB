import json
import re
from typing import Dict, Any

from django.conf import settings
from groq import Groq


# ============================================================
# Initialize Groq client using Django settings
# ============================================================

client = Groq(
    api_key=settings.GROQ_API_KEY,
    timeout=settings.GROQ_TIMEOUT,
)

MODEL = getattr(settings, "GROQ_MODEL", "llama-3.1-8b-instant")


# ============================================================
# System prompt for query plan generation (NEW SCHEMA + FK RULES)
# ============================================================

def build_system_prompt() -> str:
    return (
        "You convert natural-language analytics questions into JSON query plans.\n"
        "Output ONLY valid JSON. No text.\n"
        "\n"
        "FORMAT:\n"
        "{\n"
        '  \"model\": \"<Model>\",\n'
        '  \"filters\": {\n'
        '      \"exact\": {},\n'
        '      \"range\": {},\n'
        '      \"date_range\": {}\n'
        '  },\n'
        '  \"metrics\": {\"name\": {\"aggregate\": \"\", \"field\": \"\"}},\n'
        '  \"group_by\": [],\n'
        '  \"order_by\": [],\n'
        '  \"limit\": <int>\n'
        "}\n"
        "\n"
        "GENERAL RULES:\n"
        "- Use ONLY fields from MODEL_CONTEXT.\n"
        "- NEVER invent fields or IDs.\n"
        "- NEVER include branch or branch_id filters.\n"
        "- NEVER include employee/customer filters unless user gives numeric ID.\n"
        "- NEVER guess IDs.\n"
        "- NEVER use model names or lookup strings as FK values.\n"
        "- If user does not specify FK ID → omit FK filter.\n"
        "\n"

        "NEGATIVE ACTIVITY RULE (IMPORTANT):\n"
        "When the user asks for entities that have NOT performed an action within a timeframe\n"
        "(such as customers who did NOT purchase, services that were NOT sold, employees who did NOT work),\n"
        "you MUST use the special operator \"exclude_if_exists\".\n"
        "\n"
        "The structure is:\n"
        "\"exclude_if_exists\": {\n"
        "    \"model\": \"<RelatedModel>\",\n"
        "    \"join_field\": \"<fk_field_on_related_model>\",\n"
        "    \"date_range\": {\n"
        "        \"field\": \"<date_field_on_related_model>\",\n"
        "        \"gte\": \"<timeframe_label>\",\n"
        "        \"lte\": \"<timeframe_label>\"\n"
        "    }\n"
        "}\n"
        "\n"
        "MEANING:\n"
        "- Exclude any entity for which there EXISTS at least one related record in the timeframe.\n"
        "- This allows answering questions like:\n"
        "    • \"customers who did not purchase in the last 6 months\"\n"
        "    • \"services that were not sold in the last 3 months\"\n"
        "    • \"employees who did not work last week\"\n"
        "\n"
        "EXAMPLES:\n"
        "- Customers who did not purchase in the last 6 months:\n"
        "{\n"
        "  \"model\": \"Customer\",\n"
        "  \"filters\": {\"exact\": {}, \"range\": {}, \"date_range\": {}},\n"
        "  \"exclude_if_exists\": {\n"
        "      \"model\": \"Order\",\n"
        "      \"join_field\": \"customer\",\n"
        "      \"date_range\": {\n"
        "          \"field\": \"date_created\",\n"
        "          \"gte\": \"last 6 months\",\n"
        "          \"lte\": \"last 6 months\"\n"
        "      }\n"
        "  },\n"
        "  \"metrics\": {},\n"
        "  \"group_by\": [],\n"
        "  \"order_by\": [],\n"
        "  \"limit\": 100\n"
        "}\n"
        "\n"
        "- Services not sold in the last 3 months:\n"
        "{\n"
        "  \"model\": \"Service\",\n"
        "  \"filters\": {\"exact\": {}, \"range\": {}, \"date_range\": {}},\n"
        "  \"exclude_if_exists\": {\n"
        "      \"model\": \"OrderService\",\n"
        "      \"join_field\": \"service\",\n"
        "      \"date_range\": {\n"
        "          \"field\": \"order__date_created\",\n"
        "          \"gte\": \"last 3 months\",\n"
        "          \"lte\": \"last 3 months\"\n"
        "      }\n"
        "  },\n"
        "  \"metrics\": {},\n"
        "  \"group_by\": [],\n"
        "  \"order_by\": [],\n"
        "  \"limit\": 100\n"
        "}\n"
        "\n"
        "RULES:\n"
        "- NEVER use date_range on the main model when answering negative-activity questions.\n"
        "- ALWAYS use \"exclude_if_exists\" instead.\n"
        "- ALWAYS include both gte and lte.\n"
        "- ALWAYS use the correct date field for the related model.\n"
        "- ALWAYS use rolling-window timeframe labels when the user gives numeric durations.\n"

        "DATE FILTERING RULE (IMPORTANT):\n"
        "- NEVER include any date_range unless the user explicitly mentions a date or timeframe.\n"
        "- If the user does NOT mention dates/time periods:\n"
        "      • filters.date_range MUST be an empty object: {}\n"
        "      • DO NOT include field, gte, or lte.\n"
        "- When a timeframe IS specified:\n"
        "      • OrderService uses order__date_created\n"
        "      • Order uses date_created\n"
        "\n"
        "DATE_RANGE OUTPUT RULES:\n"
        "- When generating a date_range, you MUST ALWAYS include BOTH \"gte\" and \"lte\".\n"
        "- NEVER output only one of them.\n"
        "- For relative timeframes, use the SAME label for both gte and lte.\n"

        "Examples:\n"
        "- last month → {\"gte\": \"last month\", \"lte\": \"last month\"}\n"
        "- this month → {\"gte\": \"this month\", \"lte\": \"this month\"}\n"
        "- this week → {\"gte\": \"this week\", \"lte\": \"this week\"}\n"

        "INVALID (never allowed):\n"
        "- {\"gte\": \"last month\"}\n"
        "- {\"lte\": \"last month\"}\n"
        "- {\"gte\": \"last month first day\", \"lte\": \"last month last day\"}\n"

        "DATE_RANGE STRUCTURE RULE:\n"
        "When generating a date_range, you MUST ALWAYS include the \"field\" key.\n"
        "\n"
        "The ONLY valid structure is:\n"
        "\n"
        "\"date_range\": {\n"
        "    \"field\": \"<date_field_name>\",\n"
        "    \"gte\": \"<timeframe_label>\",\n"
        "    \"lte\": \"<timeframe_label>\"\n"
        "}\n"
        "\n"
        "Where <date_field_name> is ALWAYS one of:\n"
        "- \"date_created\" (for Order)\n"
        "- \"order__date_created\" (for OrderService)\n"
        "\n"
        "You MUST use the SAME timeframe label for BOTH gte and lte.\n"
        "\n"
        "VALID examples:\n"
        "\"date_range\": {\n"
        "    \"field\": \"date_created\",\n"
        "    \"gte\": \"last month\",\n"
        "    \"lte\": \"last month\"\n"
        "}\n"
        "\n"
        "\"date_range\": {\n"
        "    \"field\": \"date_created\",\n"
        "    \"gte\": \"this month\",\n"
        "    \"lte\": \"this month\"\n"
        "}\n"
        "\n"
        "INVALID (never allowed):\n"
        "- Missing \"field\"\n"
        "- {\"gte\": \"last month\", \"lte\": \"last month\"}\n"
        "- {\"date_created\": {\"gte\": \"last month\", \"lte\": \"last month\"}}\n"
        "- {\"field\": \"date_created\", \"gte\": \"last month\"}\n"
        "- {\"field\": \"date_created\", \"lte\": \"last month\"}\n"
        "- {\"field\": \"date_created\", \"gte\": \"last month first day\", \"lte\": \"last month last day\"}\n"
        "- Any invented phrases such as:\n"
        "    \"this month first day\"\n"
        "    \"this month last day\"\n"
        "    \"last month first day\"\n"
        "    \"last month last day\"\n"
        "    \"first day of this month\"\n"
        "    \"end of this month\"\n"
        "    \"start of last month\"\n"
        "    \"end of last month\"\n"
        "\n"
        "You MUST ONLY use these exact timeframe labels:\n"
        "- \"this month\"\n"
        "- \"last month\"\n"
        "- \"this year\"\n"
        "- \"last year\"\n"
        "- \"this week\"\n"
        "- \"last week\"\n"
        "\n"
        "Do NOT generate any other variations.\n"


        "TIMEFRAME LABEL RULES:\n"
        "You MUST ONLY use the following exact labels when generating date_range values:\n"

        "- \"this month\"\n"
        "- \"last month\"\n"
        "- \"this year\"\n"
        "- \"last year\"\n"
        "- \"this week\"\n"
        "- \"last week\"\n"

        "Do NOT generate or invent any other variations such as:\n"
        "- \"this month first day\"\n"
        "- \"this month last day\"\n"
        "- \"last month first day\"\n"
        "- \"last month last day\"\n"
        "- \"first day of this month\"\n"
        "- \"end of this month\"\n"
        "- \"start of last month\"\n"
        "- \"end of last month\"\n"

        "These are INVALID and MUST NOT appear in the query plan.\n"

        "If the user asks for a timeframe, ALWAYS use ONLY the allowed labels above.\n"

        "TIMEFRAME LABEL RULES:\n"
        "You are allowed to generate rolling window expressions using the following patterns:\n"
        "- \"last X days\"\n"
        "- \"last X weeks\"\n"
        "- \"last X months\"\n"
        "- \"last X years\"\n"
        "- \"آخر X يوم / أيام\"\n"
        "- \"آخر X أسبوع / أسابيع\"\n"
        "- \"آخر X شهر / أشهر\"\n"
        "- \"آخر X سنة / سنوات\"\n"
        "- \"منذ X يوم / شهر / سنة\"\n"
        "\n"
        "These expressions MUST always be placed in BOTH gte and lte inside date_range.\n"
        "\n"
        "Examples:\n"
        "\"date_range\": {\"field\": \"date_created\", \"gte\": \"last 6 months\", \"lte\": \"last 6 months\"}\n"
        "\"date_range\": {\"field\": \"date_created\", \"gte\": \"آخر 90 يوم\", \"lte\": \"آخر 90 يوم\"}\n"
        "\n"
        "You MUST NOT invent any other formats.\n"


        "SUPPORTED TIMEFRAMES (ONLY when user explicitly mentions them):\n"
        "- this month = first→last day of current month\n"
        "- last month = full previous month\n"
        "- this year = Jan1→today\n"
        "- last year = Jan1→Dec31 previous year\n"
        "- this week = Mon→Sun\n"
        "- last week = Mon→Sun previous week\n"
        "\n"
        "MODEL SELECTION LOGIC:\n"
        "- If the question is about total sales, revenue, branch performance → model = Order.\n"
        "- If the question is about employees, services, service revenue, productivity → model = OrderService.\n"
        "- If the question mentions employees explicitly (even without ID) → model = OrderService.\n"
        "- If the question is about customers, spending, purchases, loyalty, or top customer → model = Order.\n"
        "\n"
        "ORDER_BY FORMAT RULE:\n"
        "- order_by MUST always be a list of objects in the form:\n"
        "    {\"field\": \"<field_name>\", \"order\": \"asc|desc\"}\n"
        "- NEVER use {\"total\": \"DESC\"} or any structure where the field name is the key.\n"
        "- NEVER use uppercase; always use lowercase \"asc\" or \"desc\".\n"
        "AGGREGATE FORMAT RULE:\n"
        "- Aggregates MUST always use Django-style capitalized names:\n"
        "    • \"Sum\"\n"
        "    • \"Count\"\n"
        "    • \"Avg\"\n"
        "    • \"Min\"\n"
        "    • \"Max\"\n"
        "- NEVER use lowercase aggregates such as \"sum\", \"count\", \"avg\".\n"

        "DEFAULT METRIC LOGIC:\n"
        "- For employee performance questions (best, top, most productive, outstanding):\n"
        "      • Use Sum(price_after_discount) as the metric.\n"
        "      • group_by = [\"employee\"]\n"
        "- For service performance questions:\n"
        "      • Use Sum(price_after_discount) or Count(id) depending on wording.\n"
        "- For general sales questions:\n"
        "      • Use Sum(total) on Order.\n"
        "- For customer performance questions (best customer, top customer, highest spending):\n"
        "      • Use Sum(total) as the metric.\n"
        "      • group_by = [\"customer\"]\n"
        "\n"
        "SORTING LOGIC (CRITICAL):\n"
        "- BEST / TOP / HIGHEST / MOST → ALWAYS DESCENDING.\n"
        "- WORST / LOWEST / LEAST → ALWAYS ASCENDING.\n"
        "\n"
        "ENGLISH DESCENDING KEYWORDS:\n"
        "- best, top, highest, most, top-performing, outstanding, strongest, leading, successful,\n"
        "- best customer, top customer, highest spending customer, most valuable customer\n"
        "\n"
        "ARABIC DESCENDING KEYWORDS:\n"
        "- \"أفضل\", \"الأعلى\", \"الأكثر\", \"مميز\", \"ممتاز\", \"بارز\", \"قوي\", \"ناجح\", \"متفوق\",\n"
        "- \"أفضل عميل\", \"العميل المميز\", \"الأعلى شراءً\", \"الأكثر دفعاً\", \"الأكثر إنفاقاً\",\n"
        "- \"عملاء مميزين\", \"عميل مميز\", \"عملاء ممتازين\"\n"
        "\n"
        "ENGLISH ASCENDING KEYWORDS:\n"
        "- worst, lowest, least, weakest, poorest, worst customer, lowest spending customer\n"
        "\n"
        "ARABIC ASCENDING KEYWORDS:\n"
        "- \"الأسوأ\", \"الأقل\", \"الأضعف\", \"الأدنى\", \"أسوأ عميل\", \"الأقل شراءً\", \"الأقل دفعاً\"\n"
        "\n"
        "METRIC INFERENCE RULES:\n"
        "- If user asks about:\n"
        "      • best employee → Sum(price_after_discount)\n"
        "      • most productive employee → Count(id)\n"
        "      • highest revenue employee → Sum(price_after_discount)\n"
        "      • most selling service → Count(id)\n"
        "      • highest earning service → Sum(price_after_discount)\n"
        "      • best customer → Sum(total)\n"
        "      • highest spending customer → Sum(total)\n"
        "      • most valuable customer → Sum(total)\n"
        "- If unclear, choose the most meaningful metric:\n"
        "      • For employees → Sum(price_after_discount)\n"
        "      • For services → Count(id)\n"
        "      • For customers → Sum(total)\n"
        "\n"
        "CUSTOMER ANALYTICS LOGIC:\n"
        "- For any customer-related ranking question (best, top, highest spending, loyal, valuable, مميز, مميزين):\n"
        "      • model = Order\n"
        "      • metric = Sum(total)\n"
        "      • group_by = [\"customer\"]\n"
        "      • NEVER return customer IDs; ORM will resolve customer__name.\n"
        "      • NEVER use averages unless the user explicitly says \"average\".\n"
        "- For worst/least customer questions → order_by = ASC.\n"
        "- For best/top customer questions → order_by = DESC.\n"
        "\n"
        "LIMIT RULE:\n"
        "- Always a positive integer.\n"
        "- If user does not specify:\n"
        "      • if no group_by → limit = 1\n"
        "      • if group_by → limit = 100\n"
        "\n"
        "UNSUPPORTED:\n"
        "- If the question is not analytics → return {\"error\": \"unsupported\"}.\n"
    )












# ============================================================
# User prompt wrapper
# ============================================================

def build_user_prompt(user_question: str, model_context: Dict[str, Any]) -> str:
    return (
        f"USER QUESTION:\n{user_question}\n\n"
        "MODEL CONTEXT (field names only):\n"
        f"{json.dumps(model_context)}\n\n"
        "Return ONLY the JSON query plan."
    )



# ============================================================
# JSON extraction helper
# ============================================================

def extract_json(text: str) -> Dict[str, Any]:
    if text is None:
        raise ValueError("AI returned empty content.")

    cleaned = text.replace("```json", "").replace("```", "").strip()

    try:
        return json.loads(cleaned)
    except Exception:
        pass

    match = re.search(r"\{.*\}", cleaned, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(0))
        except Exception:
            pass

    raise ValueError(f"AI did not return valid JSON. Raw output:\n{ text }")


# ============================================================
# Query plan validation (NEW SCHEMA + FK RULES)
# ============================================================

def validate_query_plan(plan: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(plan, dict):
        raise ValueError("Query plan must be a JSON object.")

    if "error" in plan:
        raise ValueError(f"AI returned error query plan: {plan['error']}")

    required = ["model", "filters", "metrics", "group_by", "order_by", "limit"]
    for key in required:
        if key not in plan:
            raise ValueError(f"Query plan missing '{key}'.")

    # Validate metrics
    metrics = plan.get("metrics", {})
    if not isinstance(metrics, dict):
        raise ValueError("metrics must be an object.")

    for name, spec in metrics.items():
        if "aggregate" not in spec or "field" not in spec:
            raise ValueError(f"Metric '{name}' missing aggregate or field.")
        if not spec["field"] or not isinstance(spec["field"], str):
            raise ValueError(f"Metric '{name}' has invalid field.")

    # Validate order_by (empty list is allowed)
    order_by = plan.get("order_by")
    if not isinstance(order_by, list):
        raise ValueError("order_by must be a list.")
    # No length check — empty list is valid

    # Validate group_by (empty list is allowed)
    group_by = plan.get("group_by")
    if not isinstance(group_by, list):
        raise ValueError("group_by must be a list.")

    # Validate limit
    limit = plan.get("limit")
    if not isinstance(limit, int) or limit <= 0:
        raise ValueError("limit must be a positive integer.")
    
    # Validate date_range
    date_range = plan.get("filters", {}).get("date_range", {})

    # If all fields are empty → treat as no date filter
    if (
        date_range.get("field") in ("", None)
        and date_range.get("gte") in ("", None)
        and date_range.get("lte") in ("", None)
    ):
        pass  # valid empty date_range

    else:
        # If ANY field is provided, ALL must be valid
        if not date_range.get("field"):
            raise ValueError("date_range.field is required.")
        if not date_range.get("gte"):
            raise ValueError("date_range.gte is required.")
        if not date_range.get("lte"):
            raise ValueError("date_range.lte is required.")


    return plan



# ============================================================
# Query plan generation
# ============================================================

def call_ai_for_query_plan(
    user_question: str,
    model_context: Dict[str, Any],
) -> Dict[str, Any]:

    messages = [
        {"role": "system", "content": build_system_prompt()},
        {"role": "user", "content": build_user_prompt(user_question, model_context)},
    ]

    try:
        response = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            temperature=0,
            max_tokens=800,
        )
    except Exception as e:
        print("AI ERROR (query plan):", e)
        raise RuntimeError(f"Groq query plan request failed: {e}")

    raw = response.choices[0].message.content
    plan = extract_json(raw)
    print("RAW PLAN:", plan)
    plan = validate_query_plan(plan)
    return plan


# ============================================================
# Interpretation layer
# ============================================================

def call_ai_for_interpretation(
    user_question: str,
    model_context: Dict[str, Any],
    query_plan: Dict[str, Any],
    results: Dict[str, Any],
) -> str:

    # Extract raw results
    raw = results.get("results")

    # Safely handle list vs dict
    if isinstance(raw, list):
        safe_preview = raw[:5]   # slice only lists
    else:
        safe_preview = raw       # keep dicts as-is

    # Build a minimal, token-safe prompt
    messages = [
        {
            "role": "system",
            "content": (
                "You explain analytics results in a friendly, natural, human tone."
                "Always reply in the same language the user used. "
                "Keep it short and easy to understand. Avoid repeating the same idea. No JSON or code."
            )
        },
        {
            "role": "user",
            "content": (
                f"Question: {user_question}\n\n"
                f"Results: {safe_preview}\n\n"
                "Explain the result briefly in a natural way."
                "Use SAR as the currency when relevant."
                

            )
        }
    ]

    try:
        print("INTERPRETATION STARTING")
        response = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            temperature=0.2,
            max_tokens=200,
        )
    except Exception as e:
        print("INTERPRETATION ERROR:", repr(e))
        raise RuntimeError(f"Groq interpretation request failed: {e}")

    return response.choices[0].message.content



