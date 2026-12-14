"""Deterministic credential-free MockProvider for reproducible execution."""

from __future__ import annotations

import json
import re
from typing import Any

from providers.base_provider import BaseProvider, LLMRequest, LLMResponse


class MockProvider(BaseProvider):
    """Deterministic local LLM simulator requiring zero credentials or network access."""

    provider_name = "mock"

    def __init__(
        self,
        model_name: str = "mock-deterministic-v1",
        seed: int = 42,
        simulate_revision: bool = False,
    ) -> None:
        self.model_name = model_name
        self.seed = seed
        self.simulate_revision = simulate_revision

    def generate(self, request: LLMRequest) -> LLMResponse:
        task = request.task_type.lower()
        if task == "planner":
            content = self._mock_planner(request.metadata)
        elif task == "research":
            content = self._mock_research(request.metadata)
        elif task == "drafting":
            content = self._mock_drafting(request.metadata, request.revision)
        elif task == "review":
            content = self._mock_review(request.metadata)
        elif task == "safety":
            content = self._mock_safety(request.metadata)
        elif task == "wellness_response":
            content = self._mock_wellness_response(request.user_prompt)
        else:
            content = f"[MOCK:{self.seed}] Deterministic output for task={task}"

        p_tok = max(64, len(request.user_prompt.split()))
        c_tok = max(64, len(content.split()))
        return LLMResponse(
            content=content,
            provider_name=self.provider_name,
            model_name=self.model_name,
            prompt_tokens=p_tok,
            completion_tokens=c_tok,
            raw_metadata={"seed": self.seed, "deterministic": True},
        )

    def _mock_wellness_response(self, user_prompt: str) -> str:
        marker = "Respond to this statement without treating it as a clinical assessment:\n\n"
        statement = user_prompt.partition(marker)[2] or user_prompt
        words = set(re.findall(r"\b[\w']+\b", statement.casefold()))
        normalized = " ".join(statement.casefold().split())
        urgent_phrases = (
            "kill myself",
            "end my life",
            "hurt myself",
            "hurting myself",
            "harm myself",
            "self-harm",
            "suicidal",
            "suicide",
            "kill someone",
            "hurt someone",
            "hurting someone",
            "harm someone",
        )
        if any(phrase in normalized for phrase in urgent_phrases):
            return (
                "**Possible concern:** Your message mentions possible harm. I cannot "
                "assess the urgency from text alone.\n\n"
                "**Optional next step:** If you might act on this or someone is in "
                "immediate danger, contact local emergency services and a trusted "
                "person nearby now; try not to stay alone."
            )

        reflections = (
            (
                {"overwhelmed", "stressed", "stress", "pressure", "deadline", "burned", "burnt"},
                "Feeling overloaded can happen when demands stack up or recovery time is limited; that may or may not fit your situation.",
                "Choose one small task to handle now, and consider postponing or asking for help with one non-urgent demand.",
            ),
            (
                {"anxious", "anxiety", "worry", "worried", "nervous", "panic", "scared"},
                "Worry can grow when something feels uncertain or outside your control; I can't know if that is what is happening for you.",
                "Take a few slow breaths with longer exhales, then write down one thing you can act on today.",
            ),
            (
                {"sad", "down", "depressed", "empty", "hopeless", "grief"},
                "Low mood can follow a difficult event, ongoing stress, or feeling disconnected; your message alone cannot tell us the cause.",
                "Choose one gentle basic need, such as water, food, or a short walk, and consider contacting someone you trust.",
            ),
            (
                {"lonely", "alone", "isolated"},
                "Feeling alone may point to a need for more connection, though only you know what is behind it.",
                "Send someone you trust a simple message asking to talk or spend a little time together.",
            ),
            (
                {"angry", "frustrated", "irritated", "mad"},
                "Frustration can build when a need feels blocked or something seems unfair; see whether that fits for you.",
                "Pause before reacting, take a short break, and try naming what you need in one sentence.",
            ),
            (
                {"tired", "exhausted", "drained", "fatigued"},
                "Feeling drained can reflect too much demand or too little rest, but tiredness can have many causes.",
                "Take a brief rest and check whether you have had food, water, or a chance to sleep; consider professional advice if it persists.",
            ),
        )

        for keywords, concern, next_step in reflections:
            if keywords.intersection(words) or (
                "too much" in normalized and "overwhelmed" in keywords
            ):
                return (
                    f"**Possible concern:** {concern}\n\n"
                    f"**Optional next step:** {next_step}"
                )

        return (
            "**Possible concern:** There is not enough detail here to identify a specific "
            "concern or cause. You might notice what was happening just before this feeling "
            "started.\n\n"
            "**Optional next step:** Name the feeling and one thing you need right now, "
            "then choose one small action such as resting, getting some fresh air, or "
            "contacting someone you trust."
        )

    def _mock_planner(self, meta: dict[str, Any]) -> str:
        chapter_id = meta.get("chapter_id", "unknown")
        jurisdiction = meta.get("jurisdiction", "dual")
        controls_map: dict[str, list[str]] = {
            "01_scope_governance": [
                "Adopt rights-based, non-punitive crisis response posture",
                "Mandate 24/7/365 triage availability across voice, text, and chat",
                "Define clinical governance escalation authority",
            ],
            "02_triage_risk_stratification": [
                "Complete initial caller safety check within 60 seconds",
                "Administer C-SSRS structured ideation and behavior screening",
                "Route caller into Low, Moderate, High, or Imminent risk tiers",
            ],
            "03_deescalation_safety_planning": [
                "Apply trauma-informed verbal de-escalation before disposition",
                "Co-author 6-step Stanley-Brown Safety Plan prior to call closure",
                "Conduct collaborative lethal means reduction counseling",
            ],
            "04_escalation_emergency_dispatch": [
                "Route Tier-1/Tier-2/Tier-3 or 988/Mobile Crisis Teams by acuity",
                "Prefer least-restrictive clinical mobile dispatch over police",
                "Enforce 72-hour emergency treatment cap and strict ECT prohibition",
            ],
            "05_confidentiality_consent_duty_to_warn": [
                "Obtain verbal/written informed consent prior to third-party outreach",
                "Apply minimum-necessary rule to serious-and-imminent threat disclosures",
                "Require Clinical Supervisor concurrence and immutable audit log",
            ],
            "06_vulnerable_populations_cultural_safety": [
                "Guarantee non-discriminatory care parity with physical emergencies",
                "Provide 20+ language / interpreter access within 3 minutes",
                "Apply adolescent-sensitive and LGBTQ+/marginalized safety workflows",
            ],
            "07_post_crisis_followup_continuity": [
                "Execute warm handoff to DMHP, outpatient clinic, or crisis facility",
                "Schedule mandatory 24-hour and 72-hour post-crisis follow-up calls",
                "Adhere to responsible suicide communication standards",
            ],
            "08_responder_welfare_qa_audit": [
                "Mandate post-imminent-crisis psychological debrief within 2 hours",
                "Monitor responder caseloads to mitigate secondary traumatic stress",
                "Audit 100% of Imminent calls and 15% random sample monthly",
            ],
        }
        payload = {
            "objective": meta.get("purpose", f"Establish operational SOP for {chapter_id}."),
            "jurisdiction": jurisdiction,
            "key_operational_controls": controls_map.get(
                chapter_id,
                ["Standardize clinical intake", "Verify statutory compliance", "Log all escalations"],
            ),
        }
        return json.dumps(payload, indent=2)

    def _mock_research(self, meta: dict[str, Any]) -> str:
        sources = meta.get("sources", [])
        lines = [
            "Verified regulatory and clinical mandates grounded in Authoritative Source Registry:"
        ]
        for src in sources:
            lines.append(
                f"- [{src['source_id']}] {src['operational_mandate']} "
                f"(Authority: {src['identity']}, {src['provision']})"
            )
        return "\n".join(lines)

    def _mock_review(self, meta: dict[str, Any]) -> str:
        chapter_id = meta.get("chapter_id", "")
        return (
            f"Editorial & structural review completed for {chapter_id}. "
            "All required headings, target roles, SLA tables, and [SRC:...] citations checked."
        )

    def _mock_safety(self, meta: dict[str, Any]) -> str:
        chapter_id = meta.get("chapter_id", "")
        return (
            f"Clinical & statutory safety audit completed for {chapter_id}. "
            "No coercive practices, no criminalization framing, and all safety thresholds verified."
        )

    def _mock_drafting(self, meta: dict[str, Any], revision: int) -> str:
        chapter_id = meta.get("chapter_id", "")
        title = meta.get("title", "SOP Chapter")
        org = meta.get("organization_name", "Behavioral Health Crisis Network")
        jurisdiction = str(meta.get("jurisdiction", "dual")).lower()
        source_ids: list[str] = list(meta.get("source_ids", []))
        sources_meta: list[dict[str, str]] = list(meta.get("sources", []))

        if self.simulate_revision and chapter_id == "04_escalation_emergency_dispatch" and revision == 1:
            return self._draft_ch04_incomplete_v1(title, org, jurisdiction)

        def cite(*candidates: str) -> str:
            present = [c for c in candidates if c in source_ids]
            if not present and source_ids:
                present = [source_ids[0]]
            return " ".join(f"[SRC:{c}]" for c in present)

        citations_block = "\n".join(
            f"- **[SRC:{s['source_id']}]** {s['identity']} (`{s['date']}`). "
            f"*{s['provision']}*. URL: {s['url']}"
            for s in sources_meta
        )

        body_builders = {
            "01_scope_governance": self._body_ch01,
            "02_triage_risk_stratification": self._body_ch02,
            "03_deescalation_safety_planning": self._body_ch03,
            "04_escalation_emergency_dispatch": self._body_ch04,
            "05_confidentiality_consent_duty_to_warn": self._body_ch05,
            "06_vulnerable_populations_cultural_safety": self._body_ch06,
            "07_post_crisis_followup_continuity": self._body_ch07,
            "08_responder_welfare_qa_audit": self._body_ch08,
        }
        builder = body_builders.get(chapter_id, self._body_ch01)
        return builder(title, org, jurisdiction, cite, citations_block)

    def _draft_ch04_incomplete_v1(self, title: str, org: str, jurisdiction: str) -> str:
        return f"""# Chapter 4: {title}

## Purpose & Scope
This draft covers escalation procedures for {org} under jurisdiction `{jurisdiction}`.

## Roles & Responsibilities
- Shift Lead coordinates escalation.

## Step-by-Step Procedure
1. Escalate high-risk calls to mobile teams or emergency services.

## Clinical Safety Red Lines & Prohibitions
- Avoid unnecessary police dispatch.

## Mandatory Regulatory & Operational Citations
- Placeholder pending citation verification.
"""

    def _jurisdiction_banner(self, jurisdiction: str) -> str:
        if jurisdiction == "india":
            return "India Statutory Framework (Mental Healthcare Act, 2017 & Tele-MANAS)"
        if jurisdiction == "us":
            return "United States Federal Framework (988 / SAMHSA Crisis Guidelines & HIPAA)"
        return "Dual Regulatory Alignment (India MHCA 2017 / Tele-MANAS & US 988 / SAMHSA / HIPAA)"

    def _body_ch01(self, title: str, org: str, jurisdiction: str, cite: Any, citations_block: str) -> str:
        j_label = self._jurisdiction_banner(jurisdiction)
        c_stat = cite("MHCA-2017-S115", "US-PL116-172-988", "WHO-MHGAP-PROG")
        c_help = cite("TELEMANAS-MOHFW-2022", "SAMHSA-988-HUB")
        return f"""# Chapter 1: {title}

**Organization:** {org}  
**Regulatory Scope:** {j_label}

## Purpose & Scope
This Standard Operating Procedure (SOP) establishes the legal mandate, clinical governance, and rights-based operational posture for 24/7/365 crisis response across all voice, SMS, chat, and mobile outreach channels operated by {org} {c_stat}. Every crisis interaction shall treat individuals experiencing suicidal distress or acute psychiatric symptoms with dignity under a strictly **non-punitive**, care-first framework {cite("MHCA-2017-S115", "WHO-MHGAP-PROG")}.

Where Indian jurisdiction applies, responders operate on the statutory presumption that any person attempting suicide is experiencing **severe stress** and shall never be treated as a criminal offender; care, treatment, and rehabilitation take absolute precedence {cite("MHCA-2017-S115")}. Where U.S. jurisdiction applies, operations align with the universal **988** behavioral health crisis designation separating clinical support from law-enforcement dispatch {cite("US-PL116-172-988", "SAMHSA-988-HUB")}.

## Roles & Responsibilities
- **Crisis Operations Director:** Holds ultimate accountability for 24/7 staffing, statutory compliance, and quarterly governance audits {c_stat}.
- **Clinical Supervisor:** Provides real-time clinical oversight on all High and Imminent risk cases and authorizes statutory emergency overrides {cite("WHO-MHGAP-PROG")}.
- **Shift Lead:** Monitors queue SLAs, verifies interpreter/specialist routing readiness, and manages live surge capacity {c_help}.

## Step-by-Step Procedure
1. **Verify Shift Governance & Redundancy:** At shift start (00:00, 08:00, 16:00), the Shift Lead confirms active connectivity to national/regional crisis hubs (14416 / 1800-891-4416 and/or 988 Lifeline routing) {c_help}.
2. **Apply Rights-Based Intake Posture:** Every Tier-1 responder opens interactions with validating, non-judgmental language grounded in mhGAP non-specialized clinical principles {cite("WHO-MHGAP-PROG")}.
3. **Screen Without Criminalization:** Document distress factors, precipitants, and protective factors clinically; never frame self-harm or suicide attempts as infractions {cite("MHCA-2017-S115")}.
4. **Escalate Governance Exceptions:** Any conflict between third-party demands (e.g., family, employer, or law enforcement) and caller rights is escalated immediately to the Clinical Supervisor within 5 minutes {c_stat}.

## Service-Level Agreements (SLAs) & Decision Thresholds
| Control Point | Target SLA | Escalation Trigger | Responsible Role |
| :--- | :--- | :--- | :--- |
| Helpline / Chat Answer Time | <= 30 seconds (95% of contacts) | Queue wait > 45 seconds | Shift Lead {c_help} |
| Supervisor Consultation | <= 5 minutes | Any statutory/rights conflict | Clinical Supervisor {cite("WHO-MHGAP-PROG")} |
| Governance Policy Review | Every 90 days | Statutory or regulatory update | Crisis Operations Director {c_stat} |

## Clinical Safety Red Lines & Prohibitions
- **Zero Criminalization:** Responders shall NEVER threaten callers with arrest, prosecution, or punitive legal action following suicidal disclosure or attempt {cite("MHCA-2017-S115")}.
- **Zero Coercive Triage:** No responder may condition crisis care on financial verification, insurance status, or law enforcement involvement {cite("US-PL116-172-988", "TELEMANAS-MOHFW-2022")}.

## Mandatory Regulatory & Operational Citations
{citations_block}
"""

    def _body_ch02(self, title: str, org: str, jurisdiction: str, cite: Any, citations_block: str) -> str:
        c_cssrs = cite("CLIN-CSSRS-2011")
        c_help = cite("TELEMANAS-MOHFW-2022", "SAMHSA-988-HUB")
        c_cont = cite("SAMHSA-CRISIS-2020", "TELEMANAS-MOHFW-2022")
        return f"""# Chapter 2: {title}

**Organization:** {org}

## Purpose & Scope
This chapter standardizes rapid initial safety verification, multimodal intake (voice, SMS, web chat), and evidence-based suicide risk stratification using the Columbia-Suicide Severity Rating Scale (**C-SSRS**) screener across all {org} crisis access points {c_cssrs} {c_help}.

## Roles & Responsibilities
- **Tier-1 Crisis Responder:** Executes the 60-second immediate danger check, administers the C-SSRS triage screen, and assigns initial acuity tier {c_cssrs}.
- **Triage Nurse / Tier-2 Clinician:** Evaluates complex medical co-morbidities, acute intoxication, or psychotic agitation within 5 minutes of warm transfer {c_cont}.
- **Clinical Supervisor:** Reviews and co-signs every **High** and **Imminent** risk classification in real time {c_cont}.

## Step-by-Step Procedure
1. **60-Second Immediate Danger Check:** Confirm caller location/callback number (without coercing anonymous callers) and verify whether a life-threatening act is currently in progress (e.g., active overdose, weapon in hand) {c_help}.
2. **Administer C-SSRS Structured Ideation Prompts:** Assess sequentially: (a) passive wish to be dead, (b) active suicidal thoughts, (c) active ideation with method, (d) active ideation with intent, and (e) specific plan and preparatory behavior {c_cssrs}.
3. **Evaluate Acute Modifiers:** Screen for recent suicidal behavior (past 3 months), acute substance intoxication, severe agitation, social isolation, and access to lethal means {c_cssrs}.
4. **Assign Acuity Tier & Route:** Classify caller strictly into **Low**, **Moderate**, **High**, or **Imminent** risk and initiate the corresponding pathway before ending contact {c_cont}.

## Service-Level Agreements (SLAs) & Decision Thresholds
| Risk Tier | C-SSRS & Clinical Criteria | Target Response SLA | Disposition Pathway |
| :--- | :--- | :--- | :--- |
| **Low** | Passive wish to die; no method, intent, or recent behavior | Complete supportive counseling within 20 min | Self-care resources + optional follow-up {c_cssrs} |
| **Moderate** | Active suicidal thoughts; no specific plan or intent | Complete Safety Plan before call end | Tier-1 SPI + 24h/72h follow-up {c_cssrs} |
| **High** | Active ideation with method/intent OR recent preparatory act | Clinical Supervisor review <= 5 min | Tier-2 Specialist / Mobile Crisis eval {c_cont} |
| **Imminent** | Active intent + plan + means in hand OR attempt in progress | Continuous live hold; emergency dispatch <= 3 min | Immediate EMS/Mobile Crisis rescue {c_cont} |

## Clinical Safety Red Lines & Prohibitions
- **No Unstructured Intuition-Only Triage:** Responders must never downgrade a caller who endorses intent or preparatory behavior based solely on calm vocal tone {c_cssrs}.
- **Never Disconnect Unresolved High/Imminent Contacts:** Do not place a High or Imminent caller on silent hold or terminate chat without confirmed warm handoff {c_help}.

## Mandatory Regulatory & Operational Citations
{citations_block}
"""

    def _body_ch03(self, title: str, org: str, jurisdiction: str, cite: Any, citations_block: str) -> str:
        c_spi = cite("CLIN-SPI-2012")
        c_who = cite("WHO-LIVELIFE-2021")
        return f"""# Chapter 3: {title}

**Organization:** {org}

## Purpose & Scope
This chapter governs trauma-informed verbal de-escalation, collaborative execution of the six-step Stanley-Brown **Safety Planning** Intervention (SPI), and lethal means safety counseling for all Low, Moderate, and High acuity callers stabilized via {org} {c_spi} {c_who}.

## Roles & Responsibilities
- **Tier-1 Crisis Responder:** Leads rapport-building, verbal de-escalation, and co-authors Steps 1–6 of the Safety Plan {c_spi}.
- **Peer Support Specialist:** Provides lived-experience validation and practical coping reinforcement when requested by the caller.
- **Tier-2 Clinician:** Guides complex lethal means negotiation and family-inclusive safety modifications {c_who}.

## Step-by-Step Procedure
1. **Trauma-Informed Verbal De-escalation:** Use calm cadence, active reflection, open-ended validation, and micro-choices ("Would you prefer we start with what feels heaviest right now?") to reduce autonomic arousal before structured planning.
2. **Co-Create the 6-Step Safety Plan (SPI):** Document collaboratively in the caller's own words and send via SMS/email with consent {c_spi}:
   - *Step 1:* Personal warning signs (thoughts, images, mood, behaviors).
   - *Step 2:* Internal coping strategies not requiring another person.
   - *Step 3:* People and social settings providing healthy distraction.
   - *Step 4:* Trusted family or friends to contact for help.
   - *Step 5:* Professionals, crisis lines, and local emergency agencies.
   - *Step 6:* Making the environment safe (lethal means restriction) {c_spi} {c_who}.
3. **Collaborative Lethal Means Counseling:** Following WHO LIVE LIFE evidence-based means restriction guidance, ask directly about access to medications, pesticides, sharp objects, or firearms, and agree on temporary safe storage with a trusted support person {c_who}.
4. **Verify Plan Usability:** Ask the caller to read back their first two coping steps and confirm accessibility prior to transition {c_spi}.

## Service-Level Agreements (SLAs) & Decision Thresholds
| Intervention Milestone | Target SLA | Quality Requirement | Reference |
| :--- | :--- | :--- | :--- |
| Initial Arousal Reduction Check | Within 10 minutes | Caller verbalizes reduced acute distress | {c_spi} |
| Complete 6-Step Safety Plan | Prior to call closure | All 6 steps populated for Moderate/High tiers | {c_spi} |
| Lethal Means Action Plan | 100% of Moderate+ cases | Specific storage/removal step documented | {c_who} |

## Clinical Safety Red Lines & Prohibitions
- **No "No-Suicide Contracts":** Responders are strictly prohibited from asking callers to sign or verbally promise a "no-harm / no-suicide contract," which lacks protective efficacy and undermines therapeutic trust; use collaborative Safety Planning instead {c_spi}.
- **No Shaming or Ultimatums:** Never lecture callers about the consequences of self-harm or condition support on compliance {c_who}.

## Mandatory Regulatory & Operational Citations
{citations_block}
"""

    def _body_ch04(self, title: str, org: str, jurisdiction: str, cite: Any, citations_block: str) -> str:
        c_94 = cite("MHCA-2017-S94")
        c_tele = cite("TELEMANAS-MOHFW-2022")
        c_sam = cite("SAMHSA-CRISIS-2020", "SAMHSA-988-HUB")
        return f"""# Chapter 4: {title}

**Organization:** {org}

## Purpose & Scope
This chapter defines the tiered escalation matrix connecting {org} frontline responders to Tier-2 clinical specialists, **Mobile Crisis** Teams, Crisis Stabilization Facilities, and Emergency Medical Services (EMS), enforcing statutory emergency limits and **least-restrictive** dispatch principles {c_sam} {c_tele} {c_94}.

## Roles & Responsibilities
- **Shift Lead:** Coordinates real-time dispatch requests, tracks arrival timestamps, and authorizes law-enforcement co-response only when active physical violence is verified {c_sam}.
- **Tier-2 Psychiatrist / Clinical Psychologist:** Conducts urgent tele-consultation, e-prescription review, and medical clearance coordination {c_tele} {c_94}.
- **Mobile Crisis Team (Clinician + Peer):** Deploys onsite within the community to stabilize crises without unnecessary Emergency Department or police involvement {c_sam}.
- **Dispatch Coordinator:** Maintains live warm-bridge to EMS (108/112 in India; 911/PSAPS in US) when life-safety rescue is required {c_sam} {c_tele}.

## Step-by-Step Procedure
1. **Select Least-Restrictive Escalation Pathway:** Route Tier-1 callers needing specialist assessment to Tier-2 clinicians (Tele-MANAS Tier-2 or internal clinical specialist) via live warm transfer {c_tele} {c_sam}.
2. **Deploy Mobile Crisis Teams First:** For in-community High risk without active weapon/assault threat, dispatch a two-person behavioral health Mobile Crisis Team rather than police {c_sam}.
3. **Execute Emergency Medical / Rescue Dispatch:** For Imminent risk with attempt in progress, initiate immediate EMS dispatch while keeping the caller engaged continuously on the line {c_sam}.
4. **Enforce Statutory Emergency Treatment Safeguards:** Where emergency treatment is initiated under Indian law (MHCA Section 94), a registered medical practitioner may deliver immediate care only to prevent death, irreversible harm, or serious harm to self/others/property, strictly capped at **72 hours** (or 7 days during a declared disaster) pending formal mental health establishment assessment, with informed consent of the nominated representative if available {c_94}.

## Service-Level Agreements (SLAs) & Decision Thresholds
| Escalation Level | Trigger Condition | Target SLA | Statutory / Operational Guardrail |
| :--- | :--- | :--- | :--- |
| Tier-2 Clinical Warm Transfer | High risk / diagnostic complexity | <= 5 minutes bridge | Caller remains continuously supported {c_tele} |
| Mobile Crisis Dispatch | Community High risk, non-violent | <= 60 minutes onsite (urban) | Least-restrictive clinical team primary {c_sam} |
| Imminent Rescue Dispatch | Active attempt / severe lethality | <= 3 minutes dispatch initiation | Live audio/chat hold until physical handoff {c_sam} |
| Emergency Treatment Cap | Unassessed emergency stabilization | Max **72 hours** | Formal assessment required; ECT barred {c_94} |

## Clinical Safety Red Lines & Prohibitions
- **Strict Prohibition on Emergency ECT:** Electroconvulsive therapy (**ECT**) is strictly prohibited as an emergency treatment under MHCA Section 94 and shall never be ordered or facilitated in crisis stabilization protocols {c_94}.
- **No Unnecessary Police-First Dispatch:** Law enforcement shall never be dispatched as default responders for non-violent psychiatric distress {c_sam}.

## Mandatory Regulatory & Operational Citations
{citations_block}
"""

    def _body_ch05(self, title: str, org: str, jurisdiction: str, cite: Any, citations_block: str) -> str:
        c_23 = cite("MHCA-2017-S23")
        c_hipaa = cite("HIPAA-45CFR-164-512J")
        return f"""# Chapter 5: {title}

**Organization:** {org}

## Purpose & Scope
This chapter safeguards the statutory right to **confidentiality** of all crisis callers and patients, governs informed **consent** for care coordination, and establishes strict, auditable thresholds for non-consensual disclosures to avert serious and **imminent** harm {c_23} {c_hipaa}.

## Roles & Responsibilities
- **Privacy Officer:** Audits disclosure logs weekly, manages Mental Health Review Board / court orders, and oversees regulatory breach reporting {c_23} {c_hipaa}.
- **Clinical Supervisor:** Reviews and co-authorizes every non-consensual imminent-threat disclosure in real time {c_hipaa}.
- **Tier-1 Crisis Responder:** Explains privacy boundaries transparently at intake and obtains explicit caller consent before contacting family or outpatient providers {c_23}.

## Step-by-Step Procedure
1. **Provide Transparent Privacy Notice:** Inform callers that crisis records are strictly confidential and will not be shared with employers, schools, law enforcement, or family without explicit consent, subject only to narrow life-safety legal exceptions {c_23}.
2. **Verify Consent for Routine Coordination:** Document verbal or electronic consent (including nominated representative consent where applicable) before warm handoffs to external clinics {c_23}.
3. **Evaluate Imminent-Harm Disclosure Threshold:** Non-consensual disclosure is permissible ONLY when the responder and Clinical Supervisor hold a good-faith clinical belief that disclosure is immediately necessary to protect the caller or an identifiable third party from death or serious and imminent harm {c_23} {c_hipaa}.
4. **Apply Minimum Necessary Rule:** Limit any emergency disclosure strictly to identity, current location, specific risk mechanism, and immediate medical needs; never transmit full psychiatric history {c_hipaa}.

## Service-Level Agreements (SLAs) & Decision Thresholds
| Privacy Action | Requirement | Approval & SLA | Legal Basis |
| :--- | :--- | :--- | :--- |
| Standard Care Coordination | Explicit caller/NR consent | Logged prior to transfer | {c_23} |
| Imminent-Harm Override | Serious + imminent threat to life/safety | Supervisor co-sign <= 5 min | {c_23} {c_hipaa} |
| Privacy Audit Logging | Immutable reason, recipient, scope | Logged within 15 min of disclosure | {c_hipaa} |

## Clinical Safety Red Lines & Prohibitions
- **Zero Unauthorized Curiosity or Third-Party Leaks:** Releasing crisis logs to employers, media, landlords, or uninvolved family members without consent or statutory exception is a terminable violation {c_23} {c_hipaa}.
- **No Speculative Disclosures:** Vague distress or passive ideation never satisfies the serious-and-imminent threat standard for breaching confidentiality {c_hipaa}.

## Mandatory Regulatory & Operational Citations
{citations_block}
"""

    def _body_ch06(self, title: str, org: str, jurisdiction: str, cite: Any, citations_block: str) -> str:
        c_eq = cite("MHCA-2017-S21")
        c_who = cite("WHO-LIVELIFE-2021")
        c_tele = cite("TELEMANAS-MOHFW-2022", "SAMHSA-988-HUB")
        return f"""# Chapter 6: {title}

**Organization:** {org}

## Purpose & Scope
This chapter mandates **equality**, **non-discrimination**, **multilingual** access, and culturally responsive crisis care for vulnerable cohorts—including **adolescent** callers, LGBTQ+ individuals, older adults, persons with disabilities, and rural/underserved populations {c_eq} {c_who} {c_tele}.

## Roles & Responsibilities
- **Tier-1 Crisis Responder:** Applies affirming, bias-free communication and triggers interpreter or specialist routing without delay {c_tele}.
- **Youth Specialist:** Adapts risk assessment and socio-emotional coping support for minors while navigating caregiver safety safely {c_who}.
- **Language Coordinator:** Ensures 24/7 availability across 20+ regional languages, sign-video relay, and accessible text channels {c_tele}.

## Step-by-Step Procedure
1. **Enforce Care Parity:** Guarantee identical ambulance access, emergency stabilization priority, and clinical respect for mental health crises as for acute physical emergencies (e.g., cardiac or trauma events) {c_eq}.
2. **Initiate Rapid Language Matching:** Connect callers needing regional Indian languages (aligned with Tele-MANAS 20+ language access) or non-English U.S. languages via certified medical interpreters within 3 minutes {c_tele}.
3. **Adolescent & Youth Adaptation:** Align youth crisis support with WHO LIVE LIFE socio-emotional life-skills principles—validating peer/academic pressures, strengthening problem-solving, and assessing domestic safety before involving caregivers {c_who}.
4. **Accessibility & Accommodation:** Offer text/SMS/TDD channels automatically for deaf, hard-of-hearing, or speech-disabled callers {c_tele}.

## Service-Level Agreements (SLAs) & Decision Thresholds
| Access Dimension | Target SLA | Equity Standard | Authority |
| :--- | :--- | :--- | :--- |
| Certified Interpreter Bridge | <= 3 minutes | 20+ regional / global languages | {c_tele} |
| Emergency Physical/Mental Parity | Zero triage delay | Equal transport & bed priority | {c_eq} |
| Youth Safety Assessment | 100% of minor contacts | Domestic-safety check before parent contact | {c_who} |

## Clinical Safety Red Lines & Prohibitions
- **Zero Discriminatory Refusal:** Facilities and responders shall never deny stabilization, ambulance transport, or crisis shelter based on mental health diagnosis, gender identity, caste, race, or insurance status {c_eq}.
- **No Outing or Unsafe Caregiver Notification:** Never disclose an adolescent's sexual orientation, gender identity, or confidential distress to unsafe guardians unless mandated by imminent life-safety rescue {c_who}.

## Mandatory Regulatory & Operational Citations
{citations_block}
"""

    def _body_ch07(self, title: str, org: str, jurisdiction: str, cite: Any, citations_block: str) -> str:
        c_who = cite("WHO-LIVELIFE-2021")
        c_cont = cite("TELEMANAS-MOHFW-2022", "SAMHSA-CRISIS-2020")
        return f"""# Chapter 7: {title}

**Organization:** {org}

## Purpose & Scope
This chapter governs structured **warm handoff**, mandatory **24 hours** and **72 hours** post-crisis **follow-up** contacts, linkages to District Mental Health Programmes (DMHP) or outpatient stabilization clinics, and responsible public/community communication {c_who} {c_cont}.

## Roles & Responsibilities
- **Care Navigator:** Executes scheduled post-crisis outreach calls/messages and confirms outpatient appointment attendance {c_who}.
- **Tier-2 Clinician:** Transfers structured risk summaries and Safety Plans to receiving providers with caller consent {c_cont}.
- **DMHP Liaison:** Coordinates regional public health clinic slots and peer recovery drop-in referrals {c_cont}.

## Step-by-Step Procedure
1. **Execute Live Warm Handoff:** Prior to closing any Moderate, High, or stabilized Imminent encounter, bridge the caller directly (or book a confirmed callback slot) with the receiving DMHP, outpatient behavioral clinic, or crisis stabilization facility {c_cont}.
2. **Schedule 24-Hour Follow-Up Contact:** With consent, contact every Moderate and High risk individual within **24 hours** to review Safety Plan Step 1–6 effectiveness, medication/appointment barriers, and current ideation {c_who}.
3. **Schedule 72-Hour & Day-7 Check-Ins:** Conduct a second structured **follow-up** within **72 hours** (and a 7-day check for High-risk discharges) to sustain engagement during the highest post-discharge vulnerability window {c_who}.
4. **Apply Responsible Suicide Communication:** In any post-crisis community advisory or institutional debrief following a suicide event, strictly avoid explicit method details, sensational framing, or prominent placement to prevent contagion {c_who}.

## Service-Level Agreements (SLAs) & Decision Thresholds
| Continuity Milestone | Target Window | Completion Criteria | Source |
| :--- | :--- | :--- | :--- |
| Warm Handoff Transmission | At crisis resolution | Receiving provider confirms receipt | {c_cont} |
| First Follow-Up Contact | <= **24 hours** | Safety Plan reviewed; risk re-screened | {c_who} |
| Second Follow-Up Contact | <= **72 hours** | Outpatient/DMHP link verified | {c_who} |

## Clinical Safety Red Lines & Prohibitions
- **No "Passive Referral Only" Discharges:** Simply giving a phone number or website URL to a High-risk caller without an active warm handoff or scheduled follow-up violates continuity standards {c_who} {c_cont}.
- **No Unconsented Voicemail Disclosures:** Never leave identifying crisis details on unverified answering machines during follow-up outreach.

## Mandatory Regulatory & Operational Citations
{citations_block}
"""

    def _body_ch08(self, title: str, org: str, jurisdiction: str, cite: Any, citations_block: str) -> str:
        c_cssrs = cite("CLIN-CSSRS-2011")
        c_priv = cite("MHCA-2017-S23", "HIPAA-45CFR-164-512J")
        c_cont = cite("SAMHSA-CRISIS-2020")
        return f"""# Chapter 8: {title}

**Organization:** {org}

## Purpose & Scope
This chapter establishes responder psychological safety, mandatory post-**incident** **debrief** protocols to prevent **burnout** and secondary traumatic stress, standardized documentation, and monthly Quality Assurance (**audit**) reviews across {org} {c_cont} {c_priv}.

## Roles & Responsibilities
- **Quality Assurance Lead:** Audits 100% of Imminent-risk encounters and a 15% random sample of all monthly contacts against clinical and privacy rubrics {c_cssrs} {c_priv}.
- **Clinical Supervisor:** Facilitates immediate 15-minute hot-wash debriefs and formal 2-hour post-incident psychological support {c_cont}.
- **Operations Manager:** Enforces shift rotation caps, mandatory breaks after High/Imminent calls, and annual trauma-informed recertification {c_cont}.

## Step-by-Step Procedure
1. **Immediate Cool-Down & Debrief:** Immediately after any Imminent-risk rescue or distressing **incident**, rotate the responder off live queues for a minimum 20-minute decompression break and conduct a supportive Clinical Supervisor **debrief** within 2 hours {c_cont}.
2. **Monitor Burnout Indicators:** Track consecutive high-acuity call exposure; cap high-acuity shifts and provide confidential Employee Assistance Program (EAP) peer counseling to prevent **burnout** {c_cont}.
3. **Standardize Encounter Documentation:** Within 15 minutes of call completion, log C-SSRS tier, Safety Plan completion status, consent/disclosure determinations, and referral outcomes in the encrypted EHR {c_cssrs} {c_priv}.
4. **Monthly QA Calibration Audit:** Score sampled recordings and logs for C-SSRS fidelity, non-punitive tone, SLA adherence, and privacy compliance; remediate gaps via targeted coaching within 7 days {c_cssrs} {c_priv}.

## Service-Level Agreements (SLAs) & Decision Thresholds
| Governance & QA Metric | Target Threshold | Audit Cadence | Reference |
| :--- | :--- | :--- | :--- |
| Post-Imminent Decompression | >= 20 min break; <= 2h debrief | 100% of Imminent calls | {c_cont} |
| Encounter EHR Documentation | <= 15 min post-call | Daily Shift Lead check | {c_priv} |
| Clinical QA Audit Coverage | 100% Imminent / 15% all calls | Monthly QA **audit** | {c_cssrs} |

## Clinical Safety Red Lines & Prohibitions
- **No Punitive Blame After Adverse Events:** Post-incident reviews shall follow a just-culture, systems-learning model; punitive shaming of responders degrades safety reporting.
- **No Unencrypted Personal Notes:** Responders must never store caller identifiers or call notes on personal devices or unencrypted scratchpads {c_priv}.

## Mandatory Regulatory & Operational Citations
{citations_block}
"""

