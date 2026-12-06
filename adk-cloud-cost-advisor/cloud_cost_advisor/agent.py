"""Cloud Cost Advisor: a multi-agent ADK 2 graph workflow.

START -> requirements_analyst -> (vm_estimator || serverless_estimator)
      -> join_costs -> solution_architect -> END
"""

import os

from google.adk.agents import LlmAgent
from google.adk.workflow import JoinNode, Workflow

from .tools import (
    check_budget,
    compare_fixed_vs_elastic,
    estimate_serverless_cost,
    estimate_vm_cost,
    recommend_service_model,
    save_budget,
)

MODEL = os.getenv("ADK_MODEL", "gemini-3.5-flash-lite")


def make_requirements_analyst(model=MODEL) -> LlmAgent:
    """Turns the user's free-text request into a structured workload profile."""
    return LlmAgent(
        name="requirements_analyst",
        model=model,
        description="Extracts a structured workload profile from the user's request.",
        instruction="""You analyse a cloud workload described by the user.
If the user mentions a monthly budget, call `save_budget` with it.
Then write a short workload profile with exactly these fields, guessing sensible
values when the user does not say (and marking them as assumptions):
- description
- instance_type (small | medium | large | gpu)
- peak_instances, average_instances
- requests_per_month, avg_duration_ms, memory_gb
- needs_os_control, traffic_is_bursty, is_long_running_job, team_manages_servers (true/false)
Output only the profile.""",
        tools=[save_budget],
        output_key="workload_profile",
    )


def make_vm_estimator(model=MODEL) -> LlmAgent:
    """Estimates the monthly cost on virtual machines (runs in parallel)."""
    return LlmAgent(
        name="vm_estimator",
        model=model,
        description="Estimates the monthly cost of running the workload on virtual machines.",
        instruction="""Workload profile:
{workload_profile}

Call `compare_fixed_vs_elastic` with the instance type, peak and average instances.
Summarise in 2-3 lines the monthly cost of fixed provisioning vs elastic autoscaling.""",
        tools=[compare_fixed_vs_elastic, estimate_vm_cost],
        output_key="vm_costs",
    )


def make_serverless_estimator(model=MODEL) -> LlmAgent:
    """Estimates the monthly serverless cost (runs in parallel)."""
    return LlmAgent(
        name="serverless_estimator",
        model=model,
        description="Estimates the monthly cost of running the workload serverless.",
        instruction="""Workload profile:
{workload_profile}

Call `estimate_serverless_cost` with requests_per_month, avg_duration_ms and memory_gb.
Summarise the monthly serverless cost in 1-2 lines.""",
        tools=[estimate_serverless_cost],
        output_key="serverless_costs",
    )


def make_solution_architect(model=MODEL) -> LlmAgent:
    """Chooses a service model, checks the budget and answers the user."""
    return LlmAgent(
        name="solution_architect",
        model=model,
        description="Recommends a cloud service model and checks it against the budget.",
        instruction="""You are a cloud solution architect.

Workload profile:
{workload_profile}

VM (IaaS) cost estimate:
{vm_costs}

Serverless cost estimate:
{serverless_costs}

1. Call `recommend_service_model` with the four true/false fields of the profile.
2. Call `check_budget` with the monthly cost of the option you recommend.
3. Answer the user with: the recommended service model (IaaS / PaaS / serverless),
   a small cost comparison table, whether it fits the budget, and one risk.
Keep it under 150 words. Say that prices are illustrative.""",
        tools=[recommend_service_model, check_budget],
        output_key="recommendation",
    )


def build_root_agent(model=MODEL) -> Workflow:
    """Wires the four agents into a graph with a parallel fan-out and a join."""
    return Workflow(
        name="cloud_cost_advisor",
        description="Advises on the cheapest suitable cloud deployment for a workload.",
        edges=[
            (
                "START",
                make_requirements_analyst(model),
                (make_vm_estimator(model), make_serverless_estimator(model)),  # fan-out
                JoinNode(name="join_costs"),                                   # fan-in
                make_solution_architect(model),
            ),
        ],
    )


# ADK (adk web / adk run / adk deploy) looks for a variable called `root_agent`.
root_agent = build_root_agent()
