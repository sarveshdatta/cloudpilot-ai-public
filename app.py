"""CloudPilot AI — Streamlit Web UI.

A multi-step workflow frontend that wires directly into the existing
CloudPilotAI backend. No business logic is duplicated here — this module
only handles presentation and user interaction.

Run with:
    streamlit run app.py
"""

from __future__ import annotations

import os
from typing import Any

import streamlit as st

from cloud_pilot_ai.pilot import CloudPilotAI, WorkflowPhase

# --- Optional Bedrock wiring -------------------------------------------------

try:
    from cloud_pilot_ai.bedrock.service import BedrockService

    _BEDROCK_AVAILABLE = True
except Exception:  # pragma: no cover - import guard
    _BEDROCK_AVAILABLE = False


# --- Page configuration ------------------------------------------------------

st.set_page_config(
    page_title="CloudPilot AI",
    page_icon="☁️",
    layout="wide",
    initial_sidebar_state="expanded",
)


# --- Workflow steps ----------------------------------------------------------

STEP_DESCRIBE = "1. Describe"
STEP_CLARIFY = "2. Clarify"
STEP_VALIDATE = "3. Validate"
STEP_RESULTS = "4. Results"
STEP_DEPLOY = "5. Deploy"

STEPS = [STEP_DESCRIBE, STEP_CLARIFY, STEP_VALIDATE, STEP_RESULTS, STEP_DEPLOY]


# --- Session state helpers ---------------------------------------------------


def _init_state() -> None:
    """Initialize session state on first load."""
    if "pilot" not in st.session_state:
        st.session_state.pilot = _build_pilot()
    if "step" not in st.session_state:
        st.session_state.step = STEP_DESCRIBE
    if "questions" not in st.session_state:
        st.session_state.questions = None
    if "solution" not in st.session_state:
        st.session_state.solution = None
    if "deployment_result" not in st.session_state:
        st.session_state.deployment_result = None
    if "use_bedrock" not in st.session_state:
        st.session_state.use_bedrock = False


def _build_pilot(use_bedrock: bool = False) -> CloudPilotAI:
    """Construct a CloudPilotAI instance, optionally wired to Bedrock."""
    if use_bedrock and _BEDROCK_AVAILABLE:
        try:
            bedrock = BedrockService()
            return CloudPilotAI(solution_generator=_make_bedrock_generator(bedrock))
        except Exception:
            # Fall back to rule-based if Bedrock setup fails
            return CloudPilotAI()
    return CloudPilotAI()


def _make_bedrock_generator(bedrock: "BedrockService"):
    """Create a SolutionGenerator backed by Bedrock."""
    from cloud_pilot_ai.components.solution_generator import SolutionGenerator

    return SolutionGenerator(bedrock_service=bedrock)


def _reset() -> None:
    """Reset the entire workflow."""
    for key in ("pilot", "step", "questions", "solution", "deployment_result"):
        st.session_state.pop(key, None)
    _init_state()


def _goto(step: str) -> None:
    st.session_state.step = step


# --- Sidebar -----------------------------------------------------------------


def render_sidebar() -> None:
    """Render sidebar navigation and progress indicator."""
    with st.sidebar:
        st.title("☁️ CloudPilot AI")
        st.caption("AI-powered AWS Solutions Architect")
        st.divider()

        current_idx = STEPS.index(st.session_state.step)
        st.progress((current_idx + 1) / len(STEPS), text=f"Step {current_idx + 1} of {len(STEPS)}")

        st.subheader("Workflow")
        for idx, step in enumerate(STEPS):
            if idx < current_idx:
                st.markdown(f"✅ {step}")
            elif idx == current_idx:
                st.markdown(f"**➡️ {step}**")
            else:
                st.markdown(f"⬜ {step}")

        st.divider()

        if _BEDROCK_AVAILABLE:
            st.session_state.use_bedrock = st.toggle(
                "Use Amazon Bedrock",
                value=st.session_state.use_bedrock,
                help="When enabled, architecture decisions are AI-generated via Bedrock. "
                "Falls back to rule-based if unavailable.",
            )

        region = os.environ.get("BEDROCK_REGION", "ap-south-1")
        st.caption(f"Region: `{region}`")

        st.divider()
        if st.button("🔄 Start Over", use_container_width=True):
            _reset()
            st.rerun()


# --- Step 1: Describe --------------------------------------------------------


def render_describe() -> None:
    st.header("Describe your project")
    st.write(
        "Tell CloudPilot AI about your project. Include details like the goal, "
        "target users, expected traffic, budget, timeline, and any technology you already use."
    )

    example = (
        "I'm building a web application called ShopEasy, an online marketplace for "
        "local artisans. Target users are small business owners in India. We expect "
        "around 10,000 users per month with a budget of ₹50,000/month. Timeline is "
        "3 months. We're currently using React and Node.js."
    )

    description = st.text_area(
        "Project description",
        height=200,
        placeholder=example,
        key="description_input",
    )

    col1, col2 = st.columns([1, 4])
    with col1:
        analyze = st.button("🔍 Analyze Project", type="primary", use_container_width=True)

    if analyze:
        if not description or not description.strip():
            st.error("Please enter a project description before analyzing.")
            return

        # Rebuild pilot to respect the current Bedrock toggle
        st.session_state.pilot = _build_pilot(st.session_state.use_bedrock)
        pilot = st.session_state.pilot

        with st.spinner("Analyzing your project..."):
            try:
                profile = pilot.analyze(description)
                st.session_state.questions = pilot.get_questions()
            except Exception as e:
                st.error(f"Analysis failed: {e}")
                return

        st.success("Project analyzed successfully.")
        _render_profile_preview(profile)
        _goto(STEP_CLARIFY)
        st.rerun()


def _render_profile_preview(profile: Any) -> None:
    """Show what was extracted from the description."""
    with st.expander("Extracted project details", expanded=False):
        data = profile.model_dump()
        for key, value in data.items():
            if value:
                st.markdown(f"**{key.replace('_', ' ').title()}:** {value}")


# --- Step 2: Clarify ---------------------------------------------------------


def render_clarify() -> None:
    st.header("Clarification questions")
    st.write(
        "CloudPilot AI needs a bit more information to design the best architecture. "
        "Answer what you can — you can leave fields blank to skip them."
    )

    questions = st.session_state.questions or []
    if not questions:
        st.info("No additional questions needed. Proceeding to validation.")
        if st.button("Continue", type="primary"):
            st.session_state.pilot.provide_answers({})
            st.session_state.pilot.get_summary()
            _goto(STEP_VALIDATE)
            st.rerun()
        return

    priority_badges = {"high": "🔴 High", "medium": "🟡 Medium", "low": "🟢 Low"}

    with st.form("clarify_form"):
        answers: dict[str, str] = {}
        for q in questions:
            badge = priority_badges.get(q.priority, q.priority)
            st.markdown(f"**{q.question_text}**  &nbsp; {badge}")
            st.caption(q.relevance_reason)
            answers[q.category] = st.text_input(
                q.category,
                key=f"answer_{q.category}",
                label_visibility="collapsed",
            )
            st.write("")

        submitted = st.form_submit_button("Submit Answers", type="primary")

    if submitted:
        pilot = st.session_state.pilot
        with st.spinner("Processing answers..."):
            pilot.provide_answers(answers)
            pilot.get_summary()
        _goto(STEP_VALIDATE)
        st.rerun()


# --- Step 3: Validate --------------------------------------------------------


def render_validate() -> None:
    st.header("Validate requirements")
    st.write("Review the collected requirements below. Confirm to generate your AWS architecture.")

    pilot = st.session_state.pilot
    summary = pilot.summary

    if summary is None:
        st.warning("No summary available. Please go back and complete the previous steps.")
        return

    for section in summary.sections:
        with st.container(border=True):
            st.subheader(section.title)
            for label, value in section.items.items():
                st.markdown(f"**{label}:** {value}")

    if not summary.sections:
        st.info("No requirements were collected. You can still generate a baseline architecture.")

    col1, col2 = st.columns([1, 1])
    with col1:
        if st.button("⬅️ Back to Questions", use_container_width=True):
            _goto(STEP_CLARIFY)
            st.rerun()
    with col2:
        if st.button("✅ Confirm & Generate", type="primary", use_container_width=True):
            with st.spinner("Generating your AWS architecture solution..."):
                try:
                    pilot.confirm()
                    st.session_state.solution = pilot.generate_solution()
                except Exception as e:
                    st.error(f"Solution generation failed: {e}")
                    return
            _goto(STEP_RESULTS)
            st.rerun()


# --- Step 4: Results ---------------------------------------------------------


def render_results() -> None:
    st.header("Your AWS Architecture Solution")

    solution = st.session_state.solution
    if solution is None:
        st.warning("No solution generated yet.")
        return

    st.info(solution.project_summary)

    if solution.better_solution:
        with st.container(border=True):
            st.markdown("### 💡 Recommended Improvement")
            st.write(solution.better_solution)

    tab_arch, tab_tf, tab_cost, tab_sec, tab_deploy = st.tabs(
        ["🏗️ Architecture", "📜 Terraform", "💰 Cost", "🔒 Security", "🚀 Deployment"]
    )

    with tab_arch:
        _render_architecture_tab(solution)
    with tab_tf:
        _render_terraform_tab(solution)
    with tab_cost:
        _render_cost_tab(solution)
    with tab_sec:
        _render_security_tab(solution)
    with tab_deploy:
        _render_deployment_plan_tab(solution)

    st.divider()
    if st.button("🚀 Go to Deployment", type="primary"):
        _goto(STEP_DEPLOY)
        st.rerun()


def _render_architecture_tab(solution: Any) -> None:
    st.subheader("AWS Services")
    for svc in solution.services:
        with st.expander(f"**{svc.name}** — {svc.purpose}"):
            st.markdown(f"**Why selected:** {svc.why_selected}")
            if svc.alternatives_considered:
                st.markdown(f"**Alternatives considered:** {', '.join(svc.alternatives_considered)}")
            if svc.configuration:
                st.json(svc.configuration)

    st.subheader("Architecture Diagram")
    _render_mermaid(solution.diagram_mermaid)

    with st.expander("ASCII diagram (fallback)"):
        st.code(solution.diagram_ascii, language="text")

    st.subheader("Data Flow")
    st.text(solution.data_flow)


def _render_mermaid(mermaid_code: str) -> None:
    """Render a Mermaid diagram via mermaid.js, with a code fallback."""
    if not mermaid_code:
        st.info("No diagram available.")
        return

    html = f"""
    <div class="mermaid">
{mermaid_code}
    </div>
    <script type="module">
        import mermaid from 'https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.esm.min.mjs';
        mermaid.initialize({{ startOnLoad: true, theme: 'default' }});
    </script>
    """
    try:
        import streamlit.components.v1 as components

        components.html(html, height=500, scrolling=True)
    except Exception:
        st.code(mermaid_code, language="text")

    with st.expander("Mermaid source"):
        st.code(mermaid_code, language="text")


def _render_terraform_tab(solution: Any) -> None:
    st.subheader("Terraform Configuration")
    st.caption("Generated infrastructure-as-code following AWS best practices.")
    st.code(solution.terraform, language="hcl")
    st.download_button(
        "⬇️ Download main.tf",
        data=solution.terraform,
        file_name="main.tf",
        mime="text/plain",
    )


def _render_cost_tab(solution: Any) -> None:
    cost = solution.cost_estimate
    st.subheader("Monthly Cost Estimate")
    st.metric("Total Monthly Cost", f"₹{cost.monthly_total:,.2f}")

    rows = [
        {
            "Service": item.service_name,
            "Monthly Cost (₹)": f"{item.monthly_cost:,.2f}",
            "Basis": item.calculation_basis,
        }
        for item in cost.breakdown
    ]
    st.dataframe(rows, use_container_width=True, hide_index=True)

    st.subheader("Scalability Roadmap")
    cols = st.columns(len(solution.scalability.tiers))
    for col, tier in zip(cols, solution.scalability.tiers):
        with col:
            with st.container(border=True):
                st.markdown(f"#### {tier.name}")
                st.metric("Est. Monthly", f"₹{tier.estimated_monthly_cost:,.0f}")
                for change in tier.services_changes:
                    st.markdown(f"- {change}")


def _render_security_tab(solution: Any) -> None:
    sec = solution.security
    st.subheader("Security Recommendations")

    domains = {
        "IAM": sec.iam,
        "Encryption": sec.encryption,
        "VPC": sec.vpc,
        "Security Groups": sec.security_groups,
        "Secrets Management": sec.secrets_management,
        "Auditing": sec.auditing,
        "Monitoring": sec.monitoring,
    }
    for name, items in domains.items():
        with st.expander(f"🔒 {name} ({len(items)})"):
            for item in items:
                st.markdown(f"- {item}")

    if sec.dpdp_compliance:
        with st.expander(f"🇮🇳 DPDP Act Compliance ({len(sec.dpdp_compliance)})", expanded=True):
            for item in sec.dpdp_compliance:
                st.markdown(f"- {item}")


def _render_deployment_plan_tab(solution: Any) -> None:
    st.subheader("Deployment Plan")
    st.caption("Ordered by service dependencies.")
    for step in solution.deployment.steps:
        deps = f" — depends on: {', '.join(step.dependencies)}" if step.dependencies else ""
        st.markdown(f"**{step.order}. {step.service}** — {step.action}{deps}")


# --- Step 5: Deploy ----------------------------------------------------------


def render_deploy() -> None:
    st.header("Deploy to AWS")
    solution = st.session_state.solution
    if solution is None:
        st.warning("Generate a solution first.")
        return

    st.warning(
        "⚠️ Deployment provisions real AWS resources and may incur costs. "
        "Ensure your AWS credentials are configured. CloudPilot uses the standard "
        "AWS credential chain — no credentials are stored.",
        icon="⚠️",
    )

    with st.expander("Review Terraform before deploying"):
        st.code(solution.terraform, language="hcl")

    # Step 1: Plan (safe preview)
    st.subheader("Step 1 — Plan")
    if st.button("📋 Run Terraform Plan (init → validate → plan)", type="secondary"):
        _run_plan()

    result = st.session_state.deployment_result
    if result is not None:
        _render_deployment_logs(result)

        # Step 2: Apply (only after a successful plan + confirmation)
        from cloud_pilot_ai.deploy.terraform_runner import DeploymentStatus

        if result.status == DeploymentStatus.PLANNED:
            st.subheader("Step 2 — Apply")
            st.info("Plan succeeded. Confirm below to provision resources.")
            confirm = st.checkbox("I understand this will create real AWS resources")
            if st.button("🚀 Deploy to AWS", type="primary", disabled=not confirm):
                _run_apply()
        elif result.status == DeploymentStatus.APPLIED:
            st.success("✅ Deployment complete!")
            _render_outputs(result)
        elif result.status == DeploymentStatus.FAILED:
            st.error(f"Deployment failed: {result.error_message}")


def _run_plan() -> None:
    pilot = st.session_state.pilot
    progress = st.progress(0, text="Starting Terraform...")
    try:
        progress.progress(30, text="Running init / validate / plan...")
        result = pilot.deploy_solution(confirmed=False)
        progress.progress(100, text="Plan complete")
        st.session_state.deployment_result = result
    except Exception as e:
        progress.empty()
        st.error(f"Plan failed: {e}")
        return
    st.rerun()


def _run_apply() -> None:
    pilot = st.session_state.pilot
    progress = st.progress(0, text="Applying infrastructure...")
    try:
        progress.progress(40, text="Running terraform apply...")
        result = pilot.deploy_solution(confirmed=True)
        progress.progress(100, text="Apply complete")
        st.session_state.deployment_result = result
    except Exception as e:
        progress.empty()
        st.error(f"Apply failed: {e}")
        return
    st.rerun()


def _render_deployment_logs(result: Any) -> None:
    st.subheader("Deployment Logs")
    st.markdown(f"**Status:** `{result.status.value}`")
    st.caption(f"Working directory: {result.working_directory}")

    stages = [
        ("terraform init", result.init_result),
        ("terraform validate", result.validate_result),
        ("terraform plan", result.plan_result),
        ("terraform apply", result.apply_result),
    ]
    for label, cmd_result in stages:
        if cmd_result is None:
            continue
        icon = "✅" if cmd_result.success else "❌"
        with st.expander(f"{icon} {label}"):
            if cmd_result.stdout:
                st.code(cmd_result.stdout, language="text")
            if cmd_result.stderr:
                st.markdown("**stderr:**")
                st.code(cmd_result.stderr, language="text")


def _render_outputs(result: Any) -> None:
    st.subheader("Deployment Outputs")
    if result.outputs:
        for key, value in result.outputs.items():
            st.markdown(f"**{key}:** `{value}`")
    else:
        st.info("No outputs were defined in the Terraform configuration.")


# --- Main router -------------------------------------------------------------


def main() -> None:
    _init_state()
    render_sidebar()

    step = st.session_state.step
    if step == STEP_DESCRIBE:
        render_describe()
    elif step == STEP_CLARIFY:
        render_clarify()
    elif step == STEP_VALIDATE:
        render_validate()
    elif step == STEP_RESULTS:
        render_results()
    elif step == STEP_DEPLOY:
        render_deploy()


if __name__ == "__main__":
    main()
