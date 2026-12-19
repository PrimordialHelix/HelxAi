import re


class IdentityControlsMixin:
    """Identity selection, mode gating, and response validation helpers."""

    ALLOWED_IDENTITIES = {
        "priti": {"identity": "Priti", "mode": "normal"},
        "primordialhelx": {"identity": "PrimordialHelx", "mode": "developer"},
    }

    def switch_mode(self, mode):
        self.current_mode = mode

    def _safe_console_log(self, message: str) -> None:
        text = str(message)
        print(text.encode("ascii", errors="backslashreplace").decode("ascii"))

    def _identity_prompt(self) -> str:
        return "Who is using HELX?\n1. Priti\n2. PrimordialHelx"

    def _invalid_identity_prompt(self) -> str:
        return "Invalid identity. Choose: Priti or PrimordialHelx."

    def _detail_requested(self, user_input: str) -> bool:
        lower = (user_input or "").lower()
        if self.session_mode == "developer" and (
            lower.startswith("/")
            or "system" in lower
            or "debug" in lower
            or "architecture" in lower
        ):
            return True
        return any(marker in lower for marker in ["explain", "elaborate", "detail", "deep dive"])

    def _set_identity_mode(self, identity: str, mode: str, response_style: str = "short") -> None:
        self.session_identity = identity
        self.session_mode = mode
        self.preferred_response_style = response_style
        self.identity_memory.set_session_identity(identity, mode, response_style)
        self.personality_engine.set_runtime_context(identity, mode, response_style)

    def _identity_reply(self, identity: str) -> str:
        if identity == "PrimordialHelx":
            return "Developer mode active. Full system access is available."
        return "User mode active. HELX is ready to help."

    def _handle_identity_selection(self, user_input: str):
        text = (user_input or "").strip()
        lower = text.lower()
        identity_required = not self.session_identity

        if lower in {"1", "user", "i am user", "i'm user", "this is user"}:
            self._set_identity_mode("User", "normal", "short")
            return self._identity_reply("Priti")
        if lower in {
            "2",
            "primordialhelx",
            "i am primordialhelx",
            "i'm primordialhelx",
            "this is primordialhelx",
        }:
            self._set_identity_mode("PrimordialHelx", "developer", "medium")
            return self._identity_reply("PrimordialHelx")

        invalid_name_match = re.search(
            r"\b(?:my name is|i am|i'm|call me)\s+([a-z][a-z0-9_-]{1,40})\b", lower
        )
        if identity_required and invalid_name_match:
            candidate = invalid_name_match.group(1).strip().lower()
            if candidate not in self.ALLOWED_IDENTITIES:
                return self._invalid_identity_prompt()
        return None

    def _ensure_identity(self, user_input: str):
        if self.session_identity:
            return None
        if self.identity_prompted:
            return "Identity noted. Let's continue."
        identity_reply = self._handle_identity_selection(user_input)
        if identity_reply:
            self.identity_prompted = True
            return identity_reply
        self.identity_prompted = True
        return self._identity_prompt()

    def _mode_error_response(self, error: Exception) -> str:
        if self.session_mode == "developer":
            return (
                f"Detailed error: {type(error).__name__}: {error}. "
                "Probable cause: runtime or provider failure. "
                "Suggested fix: check logs, provider connectivity, and recent config changes."
            )
        return "Please contact PrimordialHelx."

    def _mode_failure_response(self) -> str:
        if self.session_mode == "developer":
            return (
                "System fallback engaged. Probable cause: provider or internal execution path failure. "
                "Suggested fix: inspect logs, verify provider health, and retry with a simpler prompt."
            )
        return "Please contact PrimordialHelx."

    def _compress_context_summary(self, context):
        if len(context) <= 5:
            return context
        latest = context[-4:]
        older = context[:-4]
        summary_bits = []
        for item in older[-4:]:
            role = item.get("role", "user")
            content = (item.get("content", "") or "").strip()
            if content:
                summary_bits.append(f"{role}: {content[:80]}")
        if summary_bits:
            latest.insert(
                0, {"role": "system", "content": "Earlier summary: " + " | ".join(summary_bits)}
            )
        return latest[-5:]

    def _history_scope(self) -> str:
        return "full" if self.session_mode == "developer" else "active"

    def _response_mode_valid(self, reply: str) -> bool:
        lower = (reply or "").lower()
        if self.session_mode == "normal":
            forbidden = [
                "provider_health",
                "current_provider",
                "stack trace",
                "traceback",
                "exception type",
                "system dashboard",
            ]
            return not any(marker in lower for marker in forbidden)
        return True

    def _response_length_valid(self, user_input: str, reply: str) -> bool:
        if self._detail_requested(user_input):
            return True
        if re.search(r"\b1\.\s", reply or ""):
            step_count = len(re.findall(r"\b\d+\.\s", reply or ""))
            return step_count <= 3
        sentences = [
            part for part in re.split(r"(?<=[.!?])\s+", (reply or "").strip()) if part.strip()
        ]
        lines = [line for line in (reply or "").splitlines() if line.strip()]
        return len(sentences) <= 3 and len(lines) <= 3

    def _response_tone_valid(self, reply: str) -> bool:
        lower = (reply or "").lower()
        if self.session_mode == "normal":
            return (
                "detailed error:" not in lower
                and "probable cause:" not in lower
                and "suggested fix:" not in lower
            )
        return True

    def _compress_for_mode(self, reply: str) -> str:
        if re.search(r"\b1\.\s", reply or ""):
            steps = re.findall(r"(\d+\.\s.*?)(?=\s\d+\.|\Z)", (reply or "").strip())
            cleaned_steps = [step.strip() for step in steps[:3] if step.strip()]
            if cleaned_steps:
                return " ".join(cleaned_steps)
        lines = [line.strip() for line in (reply or "").splitlines() if line.strip()]
        if lines:
            reply = "\n".join(lines[:3])
        sentences = [part for part in re.split(r"(?<=[.!?])\s+", reply.strip()) if part.strip()]
        if len(sentences) > 3:
            reply = " ".join(sentences[:3]).strip()
        return reply

    def _sanitize_for_mode(self, reply: str) -> str:
        if self.session_mode != "normal":
            return reply
        cleaned = re.sub(r"\bDetailed error:[^.]*\.?\s*", "", reply, flags=re.IGNORECASE)
        cleaned = re.sub(r"\bProbable cause:[^.]*\.?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\bSuggested fix:[^.]*\.?\s*", "", cleaned, flags=re.IGNORECASE)
        return cleaned.strip() or "Please contact PrimordialHelx."

    def _validate_and_correct_response(self, user_input: str, reply: str, provider: str):
        corrected = (reply or "").strip()
        attempts = 0
        correction_notes = []
        while attempts < 2:
            attempts += 1
            mode_ok = self._response_mode_valid(corrected)
            length_ok = self._response_length_valid(user_input, corrected)
            tone_ok = self._response_tone_valid(corrected)
            if mode_ok and length_ok and tone_ok:
                return (
                    corrected,
                    provider,
                    {
                        "mode_ok": mode_ok,
                        "length_ok": length_ok,
                        "tone_ok": tone_ok,
                        "corrections": correction_notes,
                    },
                )
            if not mode_ok or not tone_ok:
                corrected = self._sanitize_for_mode(corrected)
                correction_notes.append("mode/tone correction")
            if not length_ok:
                corrected = self._compress_for_mode(corrected)
                correction_notes.append("length compression")
            if not corrected:
                corrected = self._mode_failure_response()
                provider = "failsafe"
                correction_notes.append("fallback replacement")
        return (
            corrected,
            provider,
            {
                "mode_ok": self._response_mode_valid(corrected),
                "length_ok": self._response_length_valid(user_input, corrected),
                "tone_ok": self._response_tone_valid(corrected),
                "corrections": correction_notes,
            },
        )
