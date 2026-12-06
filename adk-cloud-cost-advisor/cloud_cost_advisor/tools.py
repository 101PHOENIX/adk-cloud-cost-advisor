"""Deterministic tools used by the Cloud Cost Advisor agents.

Every tool is a plain Python function. ADK reads the function name, the type
hints and the docstring and turns them into a tool schema that the LLM can call.

All prices are ILLUSTRATIVE (round numbers chosen for the class demo), not real
provider prices. The point is the cloud-economics reasoning, not the tariff.
"""

from __future__ import annotations

from google.adk.tools import ToolContext

# Illustrative on-demand prices in EUR per instance-hour (IaaS virtual machines).
INSTANCE_PRICES_EUR_PER_HOUR = {
    "small": 0.02,   # 1 vCPU, 2 GB RAM
    "medium": 0.08,  # 4 vCPU, 16 GB RAM
    "large": 0.32,   # 16 vCPU, 64 GB RAM
    "gpu": 2.50,     # 8 vCPU, 1 GPU
}
SPOT_DISCOUNT = 0.70  # spot instances: 70% cheaper, but can be reclaimed

# Illustrative serverless (Cloud Run / Lambda style) prices.
SERVERLESS_EUR_PER_MILLION_REQUESTS = 0.40
SERVERLESS_EUR_PER_GB_SECOND = 0.0000025

HOURS_PER_MONTH = 730


def _price(instance_type: str) -> float:
    key = instance_type.strip().lower()
    if key not in INSTANCE_PRICES_EUR_PER_HOUR:
        raise ValueError(
            f"Unknown instance_type '{instance_type}'. "
            f"Use one of: {', '.join(INSTANCE_PRICES_EUR_PER_HOUR)}"
        )
    return INSTANCE_PRICES_EUR_PER_HOUR[key]


def save_budget(monthly_budget_eur: float, tool_context: ToolContext) -> dict:
    """Stores the user's monthly cloud budget in the session state.

    Args:
        monthly_budget_eur: The maximum the user wants to spend per month, in EUR.

    Returns:
        A confirmation with the stored budget.
    """
    tool_context.state["budget_eur"] = float(monthly_budget_eur)
    return {"status": "saved", "budget_eur": float(monthly_budget_eur)}


def save_budget(monthly_budget_eur: float, tool_context: ToolContext) -> dict:
    """Stores the user's monthly cloud budget in the session state.

    Args:
        monthly_budget_eur: The maximum the user wants to spend per month, in EUR.

    Returns:
        A confirmation with the stored budget.
    """
    tool_context.state["budget_eur"] = float(monthly_budget_eur)
    return {"status": "saved", "budget_eur": float(monthly_budget_eur)}


def estimate_vm_cost(instance_type: str, count: int, hours: float, use_spot: bool = False) -> dict:
    """Estimates the cost of running virtual machines (IaaS) with pay-as-you-go pricing.

    Illustrates the cloud-economics rule that 1000 servers for 1 hour costs the
    same as 1 server for 1000 hours.

    Args:
        instance_type: One of 'small', 'medium', 'large', 'gpu'.
        count: Number of instances running in parallel.
        hours: How many hours each instance runs.
        use_spot: True to use spot instances (cheaper but can be interrupted).

    Returns:
        The total cost in EUR and the instance-hours consumed.
    """
    price = _price(instance_type)
    if use_spot:
        price *= 1 - SPOT_DISCOUNT
    instance_hours = count * hours
    return {
        "instance_type": instance_type,
        "count": count,
        "hours": hours,
        "spot": use_spot,
        "instance_hours": instance_hours,
        "price_eur_per_hour": round(price, 4),
        "total_cost_eur": round(instance_hours * price, 2),
    }


def compare_fixed_vs_elastic(instance_type: str, peak_instances: int, average_instances: float) -> dict:
    """Compares a month of fixed provisioning for the peak versus elastic autoscaling.

    Fixed provisioning keeps `peak_instances` running all month. Elastic
    autoscaling only pays for the `average_instances` actually needed.

    Args:
        instance_type: One of 'small', 'medium', 'large', 'gpu'.
        peak_instances: Instances needed at the busiest moment.
        average_instances: Average instances needed over the month.

    Returns:
        Monthly cost of both strategies and the saving from elasticity.
    """
    price = _price(instance_type)
    fixed = peak_instances * HOURS_PER_MONTH * price
    elastic = average_instances * HOURS_PER_MONTH * price
    return {
        "instance_type": instance_type,
        "fixed_provisioning_eur_per_month": round(fixed, 2),
        "elastic_autoscaling_eur_per_month": round(elastic, 2),
        "saving_eur_per_month": round(fixed - elastic, 2),
        "saving_percent": round(100 * (fixed - elastic) / fixed, 1) if fixed else 0.0,
    }


def estimate_serverless_cost(requests_per_month: int, avg_duration_ms: float, memory_gb: float) -> dict:
    """Estimates the monthly cost of a serverless deployment (e.g. Cloud Run, AWS Lambda).

    Serverless bills per request and per GB-second of execution, and costs
    nothing when there is no traffic (scale to zero).

    Args:
        requests_per_month: Number of requests per month.
        avg_duration_ms: Average execution time per request, in milliseconds.
        memory_gb: Memory allocated per request, in GB.

    Returns:
        The monthly cost broken down into request and compute charges.
    """
    gb_seconds = requests_per_month * (avg_duration_ms / 1000) * memory_gb
    request_cost = requests_per_month / 1_000_000 * SERVERLESS_EUR_PER_MILLION_REQUESTS
    compute_cost = gb_seconds * SERVERLESS_EUR_PER_GB_SECOND
    return {
        "gb_seconds": round(gb_seconds, 1),
        "request_cost_eur": round(request_cost, 2),
        "compute_cost_eur": round(compute_cost, 2),
        "total_cost_eur_per_month": round(request_cost + compute_cost, 2),
    }


def recommend_service_model(
    needs_os_control: bool,
    traffic_is_bursty: bool,
    is_long_running_job: bool,
    team_manages_servers: bool,
) -> dict:
    """Recommends a cloud service model (IaaS, PaaS or serverless) for a workload.

    Args:
        needs_os_control: True if the workload needs control of the operating system or custom drivers.
        traffic_is_bursty: True if traffic has large peaks and long idle periods.
        is_long_running_job: True if jobs run for many hours (e.g. batch training).
        team_manages_servers: True if the team is willing to operate servers itself.

    Returns:
        The recommended model and the reason.
    """
    if needs_os_control or (is_long_running_job and team_manages_servers):
        return {
            "model": "IaaS (virtual machines)",
            "reason": "Full control of OS and hardware; suits long-running jobs; team handles operations.",
        }
    if traffic_is_bursty and not is_long_running_job:
        return {
            "model": "Serverless (FaaS / Cloud Run)",
            "reason": "Pay per request and scale to zero; ideal for bursty, short requests.",
        }
    return {
        "model": "PaaS (managed platform, e.g. App Engine)",
        "reason": "Provider manages OS and scaling; team focuses on code.",
    }


def check_budget(estimated_monthly_cost_eur: float, tool_context: ToolContext) -> dict:
    """Checks an estimated monthly cost against the budget stored in the session state.

    Args:
        estimated_monthly_cost_eur: The monthly cost of the recommended option, in EUR.

    Returns:
        Whether the option fits the budget and the remaining margin.
    """
    budget = tool_context.state.get("budget_eur")
    if budget is None:
        return {"status": "no_budget", "message": "The user has not given a budget."}
    margin = budget - estimated_monthly_cost_eur
    return {
        "status": "within_budget" if margin >= 0 else "over_budget",
        "budget_eur": budget,
        "estimated_eur": round(estimated_monthly_cost_eur, 2),
        "margin_eur": round(margin, 2),
    }
