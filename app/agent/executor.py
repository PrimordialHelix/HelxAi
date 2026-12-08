#!/usr/bin/env python3
"""
Agent Executor module for the ALFRED agent system.

This module is the core engine that orchestrates the entire agent workflow,
handling the interaction between planner, tools, and responder.
"""

import asyncio
import logging
import time
from typing import Dict, Any, Optional

from app.agent.identity_mode import (
    IDENTITY_PROMPT,
    INVALID_IDENTITY_PROMPT,
    detect_identity,
    get_system_prompt,
    is_invalid_identity_input,
)
from app.agent.personality_layer import PersonalityEngine, detect_intent_profile
from app.agent.planner import Planner, create_planner
from app.agent.responder import Responder, create_responder
from app.agent.tools import execute_tool, get_tools_status, ToolError
from app.agent.voice_manager import VoiceManager
from app.memory.conversation_store import ConversationStore
from app.memory.dual_memory import DualMemoryManager

logger = logging.getLogger(__name__)


class AgentExecutor:
    """Core agent executor that orchestrates the entire workflow."""
    
    def __init__(self, provider: str = "groq"):
        """
        Initialize the agent executor.
        
        Args:
            provider: Provider to use for LLM calls ("groq" or "openrouter")
        """
        self.provider = provider
        self.planner: Optional[Planner] = None
        self.responder: Optional[Responder] = None
        self.execution_stats = {
            "total_requests": 0,
            "tool_usage_count": 0,
            "fallback_count": 0,
            "average_response_time": 0.0
        }
        self.session_identities: Dict[str, Dict[str, str]] = {}
        self.voice_manager = VoiceManager()
        self.personality_engine = PersonalityEngine()
        self.max_response_attempts = 2
    
    async def initialize(self):
        """Initialize the planner and responder components."""
        try:
            self.planner = await create_planner(self.provider)
            self.responder = await create_responder(self.provider)
            logger.info("HelxAI agent executor initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize HelxAI agent executor: {e}")
            raise
    
    async def run_agent(self, user_query: str, user_id: str = "default_user") -> str:
        """
        Execute the complete agent workflow for a user query with memory integration.
        
        Args:
            user_query: The user's query
            user_id: User identifier for memory context
            
        Returns:
            Final response to the user
        """
        start_time = time.time()
        self.execution_stats["total_requests"] += 1
        
        try:
            # Initialize conversation store
            conversation_store = ConversationStore()
            dual_memory = DualMemoryManager()
            memory_conversation_id = f"{user_id}:main"
            session = self.session_identities.setdefault(user_id, {})

            identity = detect_identity(user_query, session)
            if not identity:
                if is_invalid_identity_input(user_query):
                    return INVALID_IDENTITY_PROMPT
                return IDENTITY_PROMPT

            if not session.get("identity"):
                session["identity"] = identity
            lowered = user_query.strip().lower()
            if lowered in {"i am priti", "i am primordialhelx"}:
                return f"{session['identity']} mode active."

            system_prompt = get_system_prompt(identity)
            intent_profile = detect_intent_profile(user_query)
            
            # Step 0: Handle identity queries directly
            identity_query = user_query.lower().strip()
            if any(phrase in identity_query for phrase in [
                "what is my name", "who am i", "my name", "call me"
            ]):
                name = dual_memory.find_name(user_id)
                if name:
                    return f"Your name is {name}."
                
                return "I don't have your name stored yet. You can tell me your name by saying 'My name is [your name]'."
            
            # Step 1: Build compact retrieval context
            context_payload = dual_memory.build_context(user_query, memory_conversation_id, user_id)
            formatted_memory = context_payload.get("context") or None
            
            response = await self._run_pipeline(
                user_query=user_query,
                identity=identity,
                system_prompt=system_prompt,
                context=formatted_memory,
                context_payload=context_payload,
                intent_profile=intent_profile,
            )
            
            # Step 4: Store conversation in memory
            dual_memory.save_raw_message(memory_conversation_id, "user", user_query, user_id=user_id)
            dual_memory.update_priti_memory(user_query, memory_conversation_id, user_id=user_id)
            dual_memory.save_raw_message(memory_conversation_id, "assistant", response, user_id=user_id)
            await conversation_store.save_conversation(user_id, user_query, response)
            
            return response
                
        except Exception as e:
            logger.error(f"Agent execution failed: {e}")
            print("ERROR in executor:", e)
            self.execution_stats["fallback_count"] += 1
            identity = self.session_identities.get(user_id, {}).get("identity")
            system_prompt = get_system_prompt(identity or "")
            response = await self._fallback_response(user_query, identity=identity, system_prompt=system_prompt, error=e)
            
            # Still try to store the fallback response
            try:
                if identity:
                    conversation_store = ConversationStore()
                    dual_memory = DualMemoryManager()
                    memory_conversation_id = f"{user_id}:main"
                    dual_memory.save_raw_message(memory_conversation_id, "user", user_query, user_id=user_id)
                    dual_memory.update_priti_memory(user_query, memory_conversation_id, user_id=user_id)
                    dual_memory.save_raw_message(memory_conversation_id, "assistant", response, user_id=user_id)
                    await conversation_store.save_conversation(user_id, user_query, response)
            except Exception:
                pass  # Don't fail if memory storage fails
            
            return response
        finally:
            # Update execution statistics
            response_time = time.time() - start_time
            self._update_stats(response_time)

    async def run_voice_agent(
        self,
        wake_input: str,
        spoken_input: Optional[str] = None,
        user_id: str = "default_user",
        speak_response: bool = False,
    ) -> Dict[str, Any]:
        if not self.voice_manager.detect_wake_word(wake_input):
            return {"activated": False, "response": "", "transcript": ""}

        transcript = self.voice_manager.listen(spoken_input)
        if not transcript:
            return {"activated": True, "response": "", "transcript": ""}

        response = await self.run_agent(transcript, user_id=user_id)
        speech_result = self.voice_manager.speak(response) if speak_response else {"spoken": False}
        return {
            "activated": True,
            "transcript": transcript,
            "response": response,
            "speech": speech_result,
        }

    async def _run_pipeline(
        self,
        user_query: str,
        identity: str,
        system_prompt: str,
        context: Optional[str],
        context_payload: Dict[str, Any],
        intent_profile: Dict[str, Optional[str]],
    ) -> str:
        last_response = ""
        validation: Dict[str, Any] = {"valid": False, "reasons": ["not_started"]}

        for attempt in range(1, self.max_response_attempts + 1):
            plan = await self._plan_action(user_query)
            if not plan:
                logger.warning("Planner failed, falling back to direct response")
                self.execution_stats["fallback_count"] += 1
                response = await self._fallback_response(user_query, identity=identity, system_prompt=system_prompt)
            elif plan["action"] == "tool":
                response = await self._execute_tool_plan_with_context(user_query, plan, context, identity, system_prompt)
            else:
                response = await self._execute_direct_response_with_context(user_query, context, identity, system_prompt)

            response = self.personality_engine.apply_personality(
                identity=identity,
                intent=intent_profile.get("primary_intent") or "info",
                response=response,
                secondary_intent=intent_profile.get("secondary_intent"),
            )
            validation = self._validate_pipeline_output(
                identity=identity,
                response=response,
                intent_profile=intent_profile,
                context_payload=context_payload,
            )
            last_response = response
            if validation.get("valid"):
                return response

        logger.warning("Pipeline validation failed after retries: %s", validation.get("reasons", []))
        return self._safe_pipeline_fallback(identity, intent_profile, last_response)
    
    async def _plan_action(self, user_query: str) -> Optional[Dict[str, Any]]:
        """Plan the action to take for the user query."""
        if not self.planner:
            logger.error("Planner not initialized")
            return None
        
        try:
            plan = await self.planner.decide_action(user_query)
            logger.info(f"Planning completed: {plan}")
            return plan
        except Exception as e:
            logger.error(f"Planning failed: {e}")
            return None

    def _validate_pipeline_output(
        self,
        identity: str,
        response: str,
        intent_profile: Dict[str, Optional[str]],
        context_payload: Dict[str, Any],
    ) -> Dict[str, Any]:
        reasons = []
        text = (response or "").strip()
        primary_intent = intent_profile.get("primary_intent") or "info"

        if not text:
            reasons.append("empty_response")
        if context_payload.get("total_messages", 0) > 12:
            reasons.append("context_overflow")
        if identity == "Priti" and len([part for part in text.replace("?", ".").replace("!", ".").split(".") if part.strip()]) > 3:
            reasons.append("priti_length_overflow")
        if identity == "Priti":
            lowered = text.lower()
            for marker in ["agent", "routing", "memory", "debug", "architecture", "system prompt"]:
                if marker in lowered:
                    reasons.append("priti_system_leak")
                    break
        if primary_intent == "planning" and not any(token in text.lower() for token in ["1.", "2.", "step", "next"]):
            reasons.append("planning_not_structured")
        if primary_intent == "info" and any(token in text.lower() for token in ["routing", "agent selection", "memory index"]):
            reasons.append("info_internal_leak")

        return {"valid": not reasons, "reasons": reasons}

    def _safe_pipeline_fallback(
        self,
        identity: str,
        intent_profile: Dict[str, Optional[str]],
        last_response: str,
    ) -> str:
        primary_intent = intent_profile.get("primary_intent") or "info"
        if identity == "Priti":
            if primary_intent == "planning":
                return "1. Pick the first small step. 2. Do only that step now. 3. We can plan the rest after."
            if primary_intent == "emotional":
                return "That sounds like a lot. Let’s take it one small piece at a time."
            return "I can help with that. Ask me one clear question and I’ll keep it simple."

        if primary_intent == "planning":
            return "1. Identify the immediate objective. 2. Reduce it to the next executable step. 3. Re-evaluate after completion."
        if primary_intent == "emotional":
            return "The response path did not validate cleanly. Resetting to a calm supportive fallback: name the heaviest pressure point first, then reduce scope."
        return last_response or "DEBUG ERROR: pipeline validation failed and no stable response survived retry."
    
    async def _execute_tool_plan_with_context(
        self,
        user_query: str,
        plan: Dict[str, Any],
        context: Optional[str],
        identity: str,
        system_prompt: str,
    ) -> str:
        """Execute a plan that involves using a tool with context."""
        tool_name = plan.get("tool")
        tool_input = plan.get("input", user_query)
        
        # Validate tool name
        if tool_name not in ["live_info", "google_search"]:
            logger.warning(f"Unknown tool '{tool_name}' in plan, falling back to direct response")
            self.execution_stats["fallback_count"] += 1
            return await self._execute_direct_response_with_context(user_query, context, identity, system_prompt)
        
        try:
            # Execute the tool with timeout
            tool_result = await asyncio.wait_for(
                execute_tool(tool_name, tool_input), 
                timeout=5
            )
            self.execution_stats["tool_usage_count"] += 1
            logger.info(f"Tool {tool_name} executed successfully")
            
            # Generate response with tool result and context
            response = await self.responder.generate_response(
                user_query,
                tool_result,
                context,
                identity=identity,
                system_prompt=system_prompt,
            )
            return response
            
        except asyncio.TimeoutError:
            logger.error(f"Tool {tool_name} execution timed out")
            self.execution_stats["fallback_count"] += 1
            return await self._execute_direct_response_with_context(user_query, context, identity, system_prompt)
        except ToolError as e:
            logger.error(f"Tool execution failed: {e}")
            self.execution_stats["fallback_count"] += 1
            return await self._execute_direct_response_with_context(user_query, context, identity, system_prompt)
        except Exception as e:
            logger.error(f"Tool plan execution failed: {e}")
            self.execution_stats["fallback_count"] += 1
            return await self._execute_direct_response_with_context(user_query, context, identity, system_prompt)
    
    async def _execute_direct_response_with_context(
        self,
        user_query: str,
        context: Optional[str],
        identity: str,
        system_prompt: str,
    ) -> str:
        """Execute a direct response without using tools but with context."""
        try:
            response = await self.responder.generate_response(
                user_query,
                None,
                context,
                identity=identity,
                system_prompt=system_prompt,
            )
            return response
        except Exception as e:
            logger.error(f"Direct response with context failed: {e}")
            self.execution_stats["fallback_count"] += 1
            return await self._fallback_response(user_query, identity=identity, system_prompt=system_prompt, error=e)
    
    async def _fallback_response(
        self,
        user_query: str,
        identity: Optional[str] = None,
        system_prompt: Optional[str] = None,
        error: Optional[Exception] = None,
    ) -> str:
        """Generate a fallback response when normal execution fails."""
        try:
            if identity == "Priti":
                return "Something went wrong. Please contact PrimordialHelx."
            if identity == "PrimordialHelx" and error is not None:
                return f"DEBUG ERROR: {type(error).__name__}: {error}"
            # Try to use the responder directly as fallback
            if self.responder:
                return await self.responder.generate_response(
                    user_query,
                    identity=identity,
                    system_prompt=system_prompt,
                )
            else:
                return "I'm sorry, but I don't have enough information to answer that question. You might want to try rephrasing your query or ask something else."
        except Exception as e:
            logger.error(f"Fallback response failed: {e}")
            if identity == "Priti":
                return "Something went wrong. Please contact PrimordialHelx."
            if identity == "PrimordialHelx":
                return f"DEBUG ERROR: {type(e).__name__}: {e}"
            return "I'm sorry, but I don't have enough information to answer that question. You might want to try rephrasing your query or ask something else."
    
    def _update_stats(self, response_time: float):
        """Update execution statistics."""
        # Update average response time
        total_requests = self.execution_stats["total_requests"]
        current_avg = self.execution_stats["average_response_time"]
        new_avg = ((current_avg * (total_requests - 1)) + response_time) / total_requests
        self.execution_stats["average_response_time"] = new_avg
    
    async def get_status(self) -> Dict[str, Any]:
        """Get current status of the agent executor."""
        status = {
            "initialized": self.planner is not None and self.responder is not None,
            "provider": self.provider,
            "execution_stats": self.execution_stats.copy(),
            "tools_status": await get_tools_status(),
            "timestamp": time.time()
        }
        return status
    
    async def reset_stats(self):
        """Reset execution statistics."""
        self.execution_stats = {
            "total_requests": 0,
            "tool_usage_count": 0,
            "fallback_count": 0,
            "average_response_time": 0.0
        }
        logger.info("Execution statistics reset")


# Global agent executor instance
agent_executor: Optional[AgentExecutor] = None


async def get_agent_executor(provider: str = "groq") -> AgentExecutor:
    """Get or create the global agent executor instance."""
    global agent_executor
    if agent_executor is None:
        agent_executor = AgentExecutor(provider)
        await agent_executor.initialize()
    return agent_executor


async def run_agent_query(user_query: str, provider: str = "groq", user_id: str = "default_user") -> str:
    """
    Convenience function to run an agent query.
    
    Args:
        user_query: The user's query
        provider: Provider to use ("groq" or "openrouter")
        user_id: User identifier for memory context
        
    Returns:
        Final response string
    """
    executor = await get_agent_executor(provider)
    return await executor.run_agent(user_query, user_id)


async def get_agent_status() -> Dict[str, Any]:
    """Get status of the agent system."""
    if agent_executor:
        return await agent_executor.get_status()
    else:
        return {"error": "Agent executor not initialized"}
