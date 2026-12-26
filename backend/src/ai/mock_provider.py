import re
from src.ai.base_provider import AIProvider, AIResponse

INTENT_KEYWORDS = {
    "leave_policy": (
        ["leave", "casual", "sick", "vacation", "pto", "earned leave", "maternity", "paternity", "annual leave", "time off"],
        "Leave",
    ),
    "attendance_policy": (
        ["attendance", "clock in", "clock out", "check in", "late", "shift", "working hours", "biometric", "timings", "punch"],
        "Attendance",
    ),
    "payroll_salary": (
        ["salary", "payroll", "payday", "payslip", "pay slip", "bonus", "deduction", "tax", "reimbursement", "overtime", "compensation", "bank account"],
        "Payroll",
    ),
    "benefits_insurance": (
        ["benefit", "insurance", "health", "medical", "dental", "vision", "pf", "provident", "retirement", "401k", "wellness", "gym"],
        "Benefits",
    ),
    "holiday_calendar": (
        ["holiday", "festival", "public holiday", "national holiday", "company holiday", "calendar", "floating holiday"],
        "Leave",
    ),
    "wfh_policy": (
        ["work from home", "wfh", "remote", "hybrid", "telecommute", "home office", "vpn"],
        "Other",
    ),
    "onboarding_recruitment": (
        ["onboard", "onboarding", "recruitment", "interview", "joining", "new hire", "orientation", "probation", "referral", "offer letter"],
        "Other",
    ),
    "company_rules": (
        ["rule", "dress code", "conduct", "ethics", "harassment", "laptop", "security", "id card", "notice period", "resign", "termination"],
        "Other",
    ),
    "documentation": (
        ["document", "certificate", "experience letter", "bonafide", "address proof", "relieving letter", "form 16", "id proof"],
        "Other",
    ),
    "technical_support": (
        ["password", "reset", "login", "portal", "vpn error", "laptop issue", "email access", "software", "badge"],
        "Technical Support",
    ),
}

GREETING_PATTERNS = re.compile(
    r"^\s*(hi|hello|hey|good\s+(morning|afternoon|evening)|greetings|namaste)\b[!.?\s]*$",
    re.IGNORECASE,
)
THANKS_PATTERNS = re.compile(
    r"^\s*(thanks|thank you|thx|appreciate it|got it|great|helpful)\b[!.?\s]*$",
    re.IGNORECASE,
)
HELP_PATTERNS = re.compile(
    r"^\s*(help|what can you do|how can you help|menu|options)\b[!.?\s]*$",
    re.IGNORECASE,
)
STOPWORDS = {
    "the", "is", "are", "was", "were", "a", "an", "and", "or", "to", "for", "of",
    "in", "on", "at", "by", "with", "about", "as", "from", "can", "could", "would",
    "should", "do", "does", "did", "i", "my", "me", "we", "our", "you", "your", "how",
    "what", "when", "where", "which", "who", "many", "much", "get", "have", "has",
    "tell", "please", "explain", "policy", "company", "employee", "employees", "there",
    "this", "that", "it", "be", "will", "if",
}


def detect_intent_and_category(text: str) -> tuple[str, str]:
    lowered = text.lower()
    best_intent = "general_hr_query"
    best_category = "Other"
    best_hits = 0

    for intent, (keywords, category) in INTENT_KEYWORDS.items():
        hits = sum(1 for kw in keywords if kw in lowered)
        if hits > best_hits:
            best_hits = hits
            best_intent = intent
            best_category = category

    return best_intent, best_category


def _extract_relevant_sentences(query: str, chunks: list[dict], max_sentences: int = 5) -> list[str]:
    query_tokens = {
        tok
        for tok in re.findall(r"[a-z0-9]+", query.lower())
        if len(tok) > 2 and tok not in STOPWORDS
    }
    scored_sentences: list[tuple[float, str]] = []
    seen = set()

    for chunk_rank, chunk in enumerate(chunks[:3]):
        content = chunk.get("content", "")
        raw_lines = re.split(r"(?<=[.!?])\s+|\n+", content)
        for line in raw_lines:
            cleaned = line.strip(" -*\t\r\n")
            if len(cleaned) < 18:
                continue
            # Skip purely banner/header lines
            if cleaned.upper().startswith("[DEMO SAMPLE POLICY]") or cleaned.startswith("==="):
                continue
            norm = cleaned.lower()
            if norm in seen:
                continue
            seen.add(norm)

            sent_tokens = set(re.findall(r"[a-z0-9]+", norm))
            overlap = len(query_tokens & sent_tokens)
            # Prefer sentences with keyword matches plus numbers/dates/bullets
            bonus = 0.25 if re.search(r"\d", cleaned) else 0.0
            rank_bonus = max(0.0, 0.3 - chunk_rank * 0.1)
            score = overlap + bonus + rank_bonus + (float(chunk.get("score", 0.0)) * 0.5)
            scored_sentences.append((score, cleaned))

    scored_sentences.sort(key=lambda item: item[0], reverse=True)
    selected = [s for score, s in scored_sentences if score > 0.35][:max_sentences]

    # Fallback to first meaningful sentences from top chunk if query phrasing was abstract
    if not selected and chunks:
        fallback_lines = [
            ln.strip(" -*\t\r\n")
            for ln in re.split(r"(?<=[.!?])\s+|\n+", chunks[0].get("content", ""))
            if len(ln.strip()) >= 20 and not ln.strip().startswith("===")
        ]
        selected = fallback_lines[:3]

    return selected


class MockAIProvider(AIProvider):
    """Local retrieval-grounded AI provider used when IBM Watsonx credentials are not set.

    IMPORTANT: This provider NEVER claims to be connected to IBM Watsonx.
    It strictly synthesizes answers from uploaded knowledge-base documents and offers
    HR ticket escalation when relevant information is unavailable.
    """

    provider_name = "mock"
    provider_label = "Mock AI Provider (Local Demo Mode)"
    is_mock = True

    MIN_CONFIDENCE_THRESHOLD = 0.16

    def is_configured(self) -> bool:
        return True

    def generate_response(
        self,
        message: str,
        retrieved_chunks: list[dict],
        conversation_history: list[dict] | None = None,
        session_id: str | None = None,
    ) -> AIResponse:
        stripped = (message or "").strip()

        if GREETING_PATTERNS.match(stripped):
            return AIResponse(
                answer=(
                    "Hello! I am your **AI-Powered HR Support Assistant** running in **local demo mode** "
                    "(not connected to live IBM Watsonx). Ask me about leave, attendance, payroll, holidays, "
                    "benefits, work-from-home rules, onboarding, or HR documentation based on our uploaded "
                    "knowledge-base documents."
                ),
                intent="greeting",
                confidence=1.0,
                sources=[],
                needs_escalation=False,
                provider_name=self.provider_name,
                provider_label=self.provider_label,
                is_mock=True,
                metadata={"mode_notice": "Responses are generated locally from the knowledge base."},
            )

        if THANKS_PATTERNS.match(stripped):
            return AIResponse(
                answer=(
                    "You're welcome! Let me know if you have any other HR questions or if you'd like "
                    "to raise a support ticket for further assistance."
                ),
                intent="gratitude",
                confidence=1.0,
                sources=[],
                needs_escalation=False,
                provider_name=self.provider_name,
                provider_label=self.provider_label,
                is_mock=True,
            )

        if HELP_PATTERNS.match(stripped):
            return AIResponse(
                answer=(
                    "I can search the uploaded HR Knowledge Base to answer questions about:\n"
                    "- Leave policies (casual, sick, earned, parental)\n"
                    "- Attendance & working hours\n"
                    "- Salary, payroll & payslips\n"
                    "- Company holidays & floating holidays\n"
                    "- Health benefits & insurance\n"
                    "- Work-from-home / hybrid policies\n"
                    "- Onboarding, recruitment & HR documentation\n\n"
                    "If a question isn't covered in the uploaded documents, I'll offer to create an HR support ticket for you."
                ),
                intent="help",
                confidence=1.0,
                sources=[],
                needs_escalation=False,
                provider_name=self.provider_name,
                provider_label=self.provider_label,
                is_mock=True,
            )

        # Build context-aware query hint for short follow-up questions
        intent, category = detect_intent_and_category(stripped)
        if intent == "general_hr_query" and conversation_history:
            for prev in reversed(conversation_history[-4:]):
                if prev.get("sender") == "user":
                    prev_intent, prev_cat = detect_intent_and_category(prev.get("message", ""))
                    if prev_intent != "general_hr_query":
                        intent = prev_intent
                        category = prev_cat
                        break

        top_score = float(retrieved_chunks[0]["score"]) if retrieved_chunks else 0.0

        # Do NOT hallucinate policies when retrieval confidence is low
        if not retrieved_chunks or top_score < self.MIN_CONFIDENCE_THRESHOLD:
            return AIResponse(
                answer=(
                    "I couldn't find a reliable answer to that question in the currently uploaded HR "
                    "knowledge-base documents. To avoid giving inaccurate policy information, I recommend "
                    "creating an **HR Support Ticket** so our HR team can assist you directly.\n\n"
                    "Would you like to open a support ticket now?"
                ),
                intent=intent,
                confidence=top_score,
                sources=[],
                needs_escalation=True,
                suggested_category=category,
                provider_name=self.provider_name,
                provider_label=self.provider_label,
                is_mock=True,
                metadata={"reason": "insufficient_kb_match"},
            )

        # Deduplicate sources by document filename while keeping highest score
        source_map: dict[int, dict] = {}
        for chunk in retrieved_chunks:
            if float(chunk.get("score", 0.0)) < self.MIN_CONFIDENCE_THRESHOLD * 0.7:
                continue
            doc_id = chunk["document_id"]
            if doc_id not in source_map or chunk["score"] > source_map[doc_id]["score"]:
                source_map[doc_id] = {
                    "document_id": doc_id,
                    "filename": chunk["filename"],
                    "category": chunk.get("category", "General"),
                    "is_demo": bool(chunk.get("is_demo", False)),
                    "score": round(float(chunk["score"]), 3),
                    "excerpt": chunk["content"][:240].strip(),
                }
        sources = list(source_map.values())

        sentences = _extract_relevant_sentences(stripped, retrieved_chunks, max_sentences=5)
        primary_source = sources[0]["filename"] if sources else "uploaded HR documents"
        demo_note = (
            " *(demo sample policy)*"
            if any(s.get("is_demo") for s in sources)
            else ""
        )

        bullet_lines = "\n".join(f"- {sentence}" for sentence in sentences)
        answer = (
            f"Based on **{primary_source}**{demo_note}, here is the relevant information:\n\n"
            f"{bullet_lines}\n\n"
            "If your situation requires an exception or personal confirmation, you can also create an HR support ticket."
        )

        # Suggest escalation mildly if confidence is moderate-low
        needs_escalation = top_score < 0.22

        return AIResponse(
            answer=answer,
            intent=intent,
            confidence=min(0.98, round(top_score * 1.35, 3)),
            sources=sources,
            needs_escalation=needs_escalation,
            suggested_category=category,
            provider_name=self.provider_name,
            provider_label=self.provider_label,
            is_mock=True,
            metadata={"mode_notice": "Local retrieval-based mock provider (IBM Watsonx not connected)."},
        )
