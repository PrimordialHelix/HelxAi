#!/usr/bin/env python3
"""
Tools module for the ALFRED agent system.

This module contains all the tools that the agent can use,
including the Puter.js integration for real-time information.
"""

import asyncio
import logging
import json
import re
from typing import Dict, Any, Optional, Callable
from datetime import datetime

import aiohttp

from app.tools.google_search import search_google

logger = logging.getLogger(__name__)


class ToolError(Exception):
    """Custom exception for tool errors."""
    pass


class ToolsRegistry:
    """Registry for managing available tools."""
    
    def __init__(self):
        self.tools: Dict[str, Callable] = {}
        self.register_tools()
    
    def register_tools(self):
        """Register all available tools."""
        self.tools = {
            "live_info": self.get_live_info,
            "google_search": self.get_google_search,
        }
    
    async def get_live_info(self, query: str) -> str:
        """
        Get real-time information using Puter.js Gemini API.
        
        Args:
            query: The query to search for
            
        Returns:
            Clean text response from Puter.js
            
        Raises:
            ToolError: If the tool fails
        """
        # Retry logic: try up to 2 times
        for attempt in range(2):
            try:
                # Puter.js API endpoint (this would need to be the actual endpoint)
                # For now, we'll simulate the API call structure
                puter_api_url = "https://api.puter.com/v1/gemini/search"
                
                # Prepare request data
                request_data = {
                    "query": query,
                    "model": "gemini-pro",
                    "max_tokens": 1000,
                    "temperature": 0.1
                }
                
                # Make API call with reduced timeout
                timeout = aiohttp.ClientTimeout(total=5)  # 5 second timeout
                
                async with aiohttp.ClientSession(timeout=timeout) as session:
                    async with session.post(
                        puter_api_url,
                        json=request_data,
                        headers={"Content-Type": "application/json"}
                    ) as response:
                        if response.status != 200:
                            raise ToolError(f"HTTP {response.status}")
                        
                        result = await response.json()
                        
                        # Extract and normalize the response
                        if "response" in result:
                            return self._normalize_response(result["response"])
                        elif "content" in result:
                            return self._normalize_response(result["content"])
                        else:
                            raise ToolError("Invalid response format")
            
            except asyncio.TimeoutError:
                if attempt < 1:  # Retry once more
                    continue
                raise ToolError("Request timed out")
            except aiohttp.ClientError as e:
                if attempt < 1:  # Retry once more
                    continue
                raise ToolError(f"Network error: {str(e)[:100]}")
            except Exception as e:
                if attempt < 1:  # Retry once more
                    continue
                raise ToolError(f"Tool failed: {str(e)[:100]}")
    
    def _normalize_response(self, response: Any) -> str:
        """
        Normalize the response from Puter.js to clean text.
        
        Args:
            response: Raw response from Puter.js
            
        Returns:
            Clean text response
        """
        try:
            if isinstance(response, str):
                # Clean up the text
                cleaned = response.strip()
                # Remove any metadata or system messages
                cleaned = self._remove_metadata(cleaned)
                return cleaned
            elif isinstance(response, dict):
                # Extract text from structured response
                if "text" in response:
                    return self._normalize_response(response["text"])
                elif "content" in response:
                    return self._normalize_response(response["content"])
                else:
                    return str(response)
            else:
                return str(response)
        except Exception as e:
            logger.error(f"Error normalizing Puter.js response: {e}")
            return "Error processing response"
    
    def _remove_metadata(self, text: str) -> str:
        """Remove metadata and system messages from response text."""
        # Remove common metadata patterns
        metadata_patterns = [
            r"System:.*?\n",
            r"Metadata:.*?\n",
            r"Source:.*?\n",
            r"Confidence:.*?\n"
        ]
        
        for pattern in metadata_patterns:
            text = re.sub(pattern, "", text, flags=re.IGNORECASE | re.MULTILINE)
        
        return text.strip()
    
    def get_tool(self, tool_name: str) -> Optional[Callable]:
        """Get a tool function by name."""
        return self.tools.get(tool_name)
    
    def list_tools(self) -> list:
        """List all available tools."""
        return list(self.tools.keys())

    async def get_google_search(self, query: str) -> str:
        """
        Get lightweight search snippets using the Google search helper.
        """
        try:
            results = await asyncio.to_thread(search_google, query)
        except Exception as e:
            raise ToolError(f"Google search failed: {str(e)[:100]}")

        if not results:
            return "No web search results were available."

        return "\n".join(f"- {item}" for item in results[:5])


# Global tools registry instance
tools_registry = ToolsRegistry()


async def get_live_info(query: str) -> str:
    """Convenience function to get live info using the registry."""
    return await tools_registry.get_tool("live_info")(query)


async def get_google_search(query: str) -> str:
    """Convenience function to get Google search snippets using the registry."""
    return await tools_registry.get_tool("google_search")(query)


async def execute_tool(tool_name: str, input_data: str) -> str:
    """
    Execute a tool with the given name and input.
    
    Args:
        tool_name: Name of the tool to execute
        input_data: Input for the tool
        
    Returns:
        Tool result as string
        
    Raises:
        ToolError: If tool execution fails
    """
    tool = tools_registry.get_tool(tool_name)
    if not tool:
        raise ToolError(f"Unknown tool: {tool_name}")
    
    try:
        result = await tool(input_data)
        logger.info(f"Tool {tool_name} executed successfully")
        return result
    except Exception as e:
        logger.error(f"Tool {tool_name} execution failed: {e}")
        raise ToolError(f"Tool execution failed: {e}")


async def get_tools_status() -> Dict[str, Any]:
    """Get status of all tools."""
    status = {
        "available_tools": tools_registry.list_tools(),
        "timestamp": datetime.now().isoformat(),
        "status": "operational"
    }
    return status
