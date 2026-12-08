#!/usr/bin/env python3
"""
Planner module for the ALFRED agent system.

This module handles the decision-making process for the agent,
determining whether to respond directly or use a tool.
"""

import json
import inspect
import logging
import re
from typing import Dict, Any, Optional, Tuple

from app.ai_providers.groq_client import GroqClient
from app.ai_providers.openrouter_client import OpenRouterClient

logger = logging.getLogger(__name__)


class Planner:
    """Handles agent decision-making and tool selection."""
    
    def __init__(self, provider: str = "groq"):
        """
        Initialize the planner with the specified provider.
        
        Args:
            provider: Provider to use for planning ("groq" or "openrouter")
        """
        self.provider = provider
        self.client = self._get_client(provider)
        
        # Decision prompts
        self.decision_prompt = """You are Helx, an AI assistant. Decide if you need to use a tool to answer this query or if you can respond directly.

Query: {query}

Available tools:
- live_info: For real-time information (weather, news, current events, factual queries needing fresh data)
- google_search: For web lookups and search snippets when the user explicitly wants search results

Respond with ONLY JSON in this exact format:
{{
  "action": "respond" OR "tool",
  "tool": "tool_name" (only if action is "tool"),
  "input": "rewritten query for the tool"
}}

Examples:
{{
  "action": "respond"
}}

{{
  "action": "tool",
  "tool": "live_info",
  "input": "current weather in New York"
}}

{{
  "action": "tool",
  "tool": "google_search",
  "input": "latest AI news"
}}

DO NOT add any explanation or additional text. Return ONLY the JSON object."""
    
    def _get_client(self, provider: str):
        """Get the appropriate AI client based on provider."""
        if provider == "groq":
            return GroqClient()
        elif provider == "openrouter":
            return OpenRouterClient()
        else:
            raise ValueError(f"Unsupported provider: {provider}")
    
    def _validate_json_response(self, response: str) -> Dict[str, Any]:
        """Validate and parse the JSON response from the LLM."""
        try:
            # Clean the response to extract JSON
            # Remove any markdown code blocks or extra text
            json_matches = re.findall(r'\{.*?\}', response, re.DOTALL)
            
            # Try to parse each potential JSON block
            for json_str in json_matches:
                try:
                    parsed = json.loads(json_str)
                    
                    # Validate required fields
                    if "action" not in parsed:
                        continue
                    
                    # Validate action value
                    if parsed["action"] not in ["respond", "tool"]:
                        continue
                    
                    if parsed["action"] == "tool":
                        if "tool" not in parsed or "input" not in parsed:
                            continue
                        
                        if parsed["tool"] not in ["live_info", "google_search"]:
                            continue
                    
                    # Return first valid JSON
                    return parsed
                    
                except json.JSONDecodeError:
                    continue
            
            # If no valid JSON found, return safe fallback
            logger.warning("No valid JSON found in planner response, using fallback")
            return {"action": "respond"}
                
        except Exception as e:
            logger.error(f"Error validating planner response: {e}")
            return {"action": "respond"}

    async def _call_client(self, prompt: str) -> str:
        result = self.client.generate_response(prompt)
        if inspect.isawaitable(result):
            result = await result
        if isinstance(result, tuple):
            return (result[0] or "").strip()
        return (result or "").strip()
    
    async def decide_action(self, query: str) -> Optional[Dict[str, Any]]:
        """
        Decide whether to respond directly or use a tool.
        
        Args:
            query: User query
            
        Returns:
            Dict with action decision or None if failed
        """
        try:
            # Prepare the prompt
            prompt = self.decision_prompt.format(query=query)
            
            # Get response from LLM
            response = await self._call_client(prompt)
            
            if not response:
                logger.error("Empty response from LLM in planner")
                return None
            
            # Validate and parse JSON response
            decision = self._validate_json_response(response)
            
            if decision:
                logger.info(f"Planner decision: {decision}")
                return decision
            else:
                logger.error("Invalid planner response format")
                return None
                
        except Exception as e:
            logger.error(f"Error in planner decision: {e}")
            return None


async def create_planner(provider: str = "groq") -> Planner:
    """Create and initialize a planner instance."""
    planner = Planner(provider)
    return planner
