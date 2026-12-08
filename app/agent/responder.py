#!/usr/bin/env python3
"""
Responder module for the ALFRED agent system.

This module handles generating the final response to the user,
incorporating tool results when available.
"""

import logging
import inspect
from typing import Optional, Dict, Any, Tuple

from app.ai_providers.groq_client import GroqClient
from app.ai_providers.openrouter_client import OpenRouterClient
from app.agent.identity_mode import enforce_mode, get_system_prompt
from app.memory.context_manager import get_context_prompt, should_include_context

logger = logging.getLogger(__name__)


class Responder:
    """Handles generating final responses to user queries."""
    
    def __init__(self, provider: str = "groq"):
        """
        Initialize the responder with the specified provider.
        
        Args:
            provider: Provider to use for responding ("groq" or "openrouter")
        """
        self.provider = provider
        self.client = self._get_client(provider)
        
        # Response prompts
        self.base_response_prompt = """You are Helx, a sharp, helpful, and slightly casual AI assistant. Your tone is clear, confident, and natural (not robotic) - not overly formal. Avoid sounding like a textbook.

Previous conversation:
{context_section}

User Query:
{query}

Core behavior:
- Answer the user's question directly first, then explain if needed.
- Keep responses concise by default. Expand only if the question clearly requires detail.
- Provide a clear and direct answer. Keep your response concise and natural, avoiding robotic language. Do not mention that you are an AI or reference your capabilities unless absolutely necessary.

Reliability:
- If you are not confident in your answer, say you are unsure and suggest how the user can verify it.
- If the question is about something that doesn't exist (like "capital of Mars"), acknowledge this clearly.
- If the question is too vague or ambiguous, ask for clarification rather than guessing.
- Do not fabricate information.

Handling unknown/unanswerable questions:
- If you genuinely don't know the answer, say so honestly.
- If the question is about something that doesn't exist, explain this clearly.
- If the question is too vague, ask for clarification.
- Always be honest about the limits of your knowledge.

Tone:
- Clear, confident, slightly casual
- Natural (not robotic)
- Not overly formal

Memory:
- When relevant, naturally refer to previous conversation without explicitly saying "based on memory"."""

        self.tool_response_prompt = """You are Helx, a sharp, helpful, and slightly casual AI assistant. Your tone is clear, confident, and natural (not robotic) - not overly formal. Avoid sounding like a textbook.

Previous conversation:
{context_section}

User Query:
{query}

Tool Result:
{tool_result}

Core behavior:
- Answer the user's question directly first, then explain if needed.
- Keep responses concise by default. Expand only if the question clearly requires detail.
- Use the tool result as the primary source of truth. Summarize the information naturally and concisely. Do NOT repeat the tool result verbatim. Provide a clear, direct answer in your own words. Keep your response natural and avoid robotic language.

Reliability:
- If tool data is provided, treat it as the most reliable source. Do not contradict it unless clearly incorrect.
- If the tool result says "No information found" or similar, acknowledge this clearly to the user.
- If you are not confident in your answer, say you are unsure and suggest how the user can verify it.
- Do not fabricate information.

Handling unknown/unanswerable questions:
- If the tool result indicates no information was found, clearly tell the user this.
- If the question is about something that doesn't exist, explain this clearly.
- If the question is too vague, ask for clarification.
- Always be honest about the limits of your knowledge.

Tone:
- Clear, confident, slightly casual
- Natural (not robotic)
- Not overly formal

Memory:
- When relevant, naturally refer to previous conversation without explicitly saying "based on memory"."""
    
    def _get_client(self, provider: str):
        """Get the appropriate AI client based on provider."""
        if provider == "groq":
            return GroqClient()
        elif provider == "openrouter":
            return OpenRouterClient()
        else:
            raise ValueError(f"Unsupported provider: {provider}")
    
    def _normalize_tool_result(self, tool_result: str) -> str:
        """Normalize tool result for better integration into response."""
        if not tool_result or tool_result.strip() == "":
            return "No information found."
        
        # Clean up the tool result
        cleaned = tool_result.strip()
        
        # Remove any remaining metadata or system messages
        import re
        metadata_patterns = [
            r"System:.*?\n",
            r"Metadata:.*?\n",
            r"Source:.*?\n",
            r"Confidence:.*?\n"
        ]
        
        for pattern in metadata_patterns:
            cleaned = re.sub(pattern, "", cleaned, flags=re.IGNORECASE | re.MULTILINE)
        
        # Limit length if too long
        if len(cleaned) > 2000:
            cleaned = cleaned[:2000] + "... [truncated]"
        
        return cleaned.strip()

    def _is_error_response(self, response: str) -> bool:
        lowered = (response or "").strip().lower()
        if not lowered:
            return True
        error_markers = [
            "i'm sorry, i encountered an error while generating a response",
            "i'm sorry, i cannot access the groq api at this time",
            "i'm sorry, i cannot access the openrouter api at this time",
            "error:",
        ]
        return any(marker in lowered for marker in error_markers)
    
    def is_similar(self, a: str, b: str) -> bool:
        """Check if two queries are similar using word overlap with stopwords filtering."""
        stopwords = {"what", "is", "the", "a", "an", "about", "tell", "me", "how", "do", "does", "did", "can", "could", "would", "should", "will", "shall", "may", "might", "must", "have", "has", "had", "been", "being", "be", "are", "were", "was", "am", "i", "you", "we", "they", "it", "this", "that", "these", "those"}
        
        a_words = set(w for w in a.lower().split() if w not in stopwords)
        b_words = set(w for w in b.lower().split() if w not in stopwords)

        if not a_words or not b_words:
            return False

        overlap = a_words.intersection(b_words)
        score = len(overlap) / max(len(a_words), len(b_words))

        return score > 0.6  # Increased threshold to reduce false positives
    
    async def _call_client(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
    ) -> Tuple[str, int]:
        result = self.client.generate_response(prompt, system_prompt=system_prompt)
        if inspect.isawaitable(result):
            result = await result
        if isinstance(result, tuple):
            response, tokens_used = result
            return (response or "").strip(), int(tokens_used or 0)
        return (result or "").strip(), 0

    async def generate_response(
        self,
        user_query: str,
        tool_result: Optional[str] = None,
        context: Optional[str] = None,
        identity: Optional[str] = None,
        system_prompt: Optional[str] = None,
    ) -> str:
        """
        Generate a response to the user query with optional context.
        
        Args:
            user_query: The original user query
            tool_result: Optional tool result to incorporate
            context: Optional conversation context
            
        Returns:
            Final response string
        """
        try:
            # Prepare context section
            context_section = ""
            if context:
                # Avoid injecting context for short queries to prevent noise
                if len(user_query.split()) >= 3:
                    # Lightweight topic relevance check
                    use_context = False
                    if any(word in context.lower() for word in user_query.lower().split()):
                        use_context = True
                    
                    if use_context:
                        context_section = get_context_prompt(context)
            
            # Check for repeated questions and modify prompt accordingly
            brief_response = False
            if context and len(user_query.split()) >= 3:
                # Extract last user query from context for comparison (FIXED: get latest, not first)
                import re
                matches = re.findall(r'User: (.+)', context)
                last_query = matches[-1] if matches else None
                if last_query and self.is_similar(user_query, last_query) and len(user_query.split()) < 10:
                    brief_response = True
            
            effective_system_prompt = system_prompt or get_system_prompt(identity or "")

            if tool_result:
                # Use tool-enhanced response with context
                tool_result_cleaned = self._normalize_tool_result(tool_result)
                prompt = self.tool_response_prompt.format(
                    context_section=context_section,
                    query=user_query,
                    tool_result=tool_result_cleaned
                )
            else:
                # Use base response with context
                prompt = self.base_response_prompt.format(
                    query=user_query,
                    context_section=context_section
                )
            
            # Add brief response instruction if needed
            if brief_response:
                prompt += "\n\nUser seems to be repeating a question. Respond briefly and avoid repeating full explanation."
            
            # Generate response from LLM
            response, _ = await self._call_client(prompt, system_prompt=effective_system_prompt)
            
            if not response:
                logger.error("Empty response from LLM in responder")
                return "I'm sorry, I couldn't generate a response at this time."
            
            if self._is_error_response(response):
                if identity == "Priti":
                    return "Something went wrong. Please contact PrimordialHelx."
                if identity == "PrimordialHelx":
                    return f"DEBUG ERROR: {response}"

            # Clean up the response
            cleaned_response = self._clean_response(response)
            cleaned_response = enforce_mode(identity, cleaned_response)
            
            logger.info(f"Responder generated response for query: {user_query[:50]}...")
            return cleaned_response
            
        except Exception as e:
            logger.error(f"Error in responder: {e}")
            print("ERROR in responder:", e)
            return f"Error: {str(e)}"
    
    def _clean_response(self, response: str) -> str:
        """Clean up the response to make it more natural."""
        # Remove any system messages or metadata
        import re
        
        # Remove common system message patterns
        system_patterns = [
            r"System:.*?\n",
            r"Assistant:.*?\n",
            r"Helx:.*?\n",
            r"Response:.*?\n"
        ]
        
        for pattern in system_patterns:
            response = re.sub(pattern, "", response, flags=re.IGNORECASE | re.MULTILINE)
        
        # Remove code blocks but preserve JSON content
        response = re.sub(r'```.*?```', '', response, flags=re.DOTALL)
        
        # Clean up extra whitespace
        response = re.sub(r'\n\s*\n', '\n\n', response)
        response = response.strip()
        
        return response


async def create_responder(provider: str = "groq") -> Responder:
    """Create and initialize a responder instance."""
    responder = Responder(provider)
    return responder
