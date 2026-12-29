"""
把 python-a2a 的 MCP 工具转换为带参数 Schema 的 LangChain StructuredTool。

背景：
python-a2a 0.5.4 自带的 to_langchain_tool() 把所有 MCP 工具都包装成只接收单个
`input` 字符串的 LangChain Tool。Agent 调用 query_train 这类多参数工具时，
LLM 只能传 {"input": "..."}，服务端 FastMCP 会把 input 原样当作关键字参数
传给工具函数，于是报：
TypeError: query_train() got an unexpected keyword argument 'input'

这里的实现直接读取 MCP 服务 GET /tools 返回的 parameters(JSON Schema)，
用 StructuredTool.from_function(args_schema=...) 保留每个工具的真实参数，
调用时再把命名参数 POST 到 /tools/{tool_name}。
"""

import json
from typing import Any, Dict, List

import requests
from langchain_core.tools import StructuredTool


def _normalize_schema(schema: Any) -> Dict[str, Any]:
    """把 FastMCP 返回的 parameters 统一成合法的 object JSON Schema。"""
    if isinstance(schema, dict) and schema.get("type") == "object":
        schema = dict(schema)
        schema.setdefault("properties", {})
        schema.setdefault("required", [])
        return schema

    # 兼容个别版本可能返回的参数列表格式
    if isinstance(schema, list):
        properties = {}
        required = []
        for param in schema:
            if not isinstance(param, dict) or not param.get("name"):
                continue
            properties[param["name"]] = {
                "type": param.get("type", "string"),
                "description": param.get("description", ""),
            }
            if param.get("required"):
                required.append(param["name"])
        return {"type": "object", "properties": properties, "required": required}

    return {"type": "object", "properties": {}, "required": []}


def _response_to_text(response: requests.Response) -> str:
    """把 MCP 的 MCPResponse 格式转换成可交给 LLM 的文本。"""
    response.raise_for_status()
    result = response.json()

    if isinstance(result, dict):
        content = result.get("content")
        if isinstance(content, list):
            texts = [item.get("text", "") for item in content if isinstance(item, dict) and item.get("type") == "text"]
            text = "\n".join(texts) if texts else json.dumps(result, ensure_ascii=False)
        else:
            text = json.dumps(result, ensure_ascii=False)
        if result.get("isError"):
            return f"Error: {text}"
        return text

    if isinstance(result, str):
        return result
    return json.dumps(result, ensure_ascii=False)


def call_mcp_tool(base_url: str, tool_name: str, arguments: Dict[str, Any], timeout: int = 120) -> str:
    """同步调用一个 MCP 工具，失败时返回错误文本而不是抛异常中断 Agent。"""
    try:
        response = requests.post(
            f"{base_url.rstrip('/')}/tools/{tool_name}",
            json=arguments,
            timeout=timeout,
        )
        return _response_to_text(response)
    except Exception as exc:
        return f"Error calling MCP tool {tool_name}: {exc}"


def load_mcp_tools(base_url: str, timeout: int = 10) -> List[StructuredTool]:
    """
    从 MCP 服务的 /tools 接口加载全部工具，并转换成参数 Schema 正确的 LangChain 工具。

    参数:
        base_url: MCP 服务地址，例如 http://127.0.0.1:8001
        timeout: 获取工具列表的超时时间（秒）

    返回:
        StructuredTool 列表，可直接传给 create_tool_calling_agent / AgentExecutor
    """
    url = base_url.rstrip("/")
    response = requests.get(f"{url}/tools", timeout=timeout)
    response.raise_for_status()
    tools_info = response.json()

    tools: List[StructuredTool] = []
    for info in tools_info:
        name = info.get("name")
        if not name:
            continue

        description = info.get("description") or f"MCP Tool: {name}"
        schema = _normalize_schema(info.get("parameters"))

        def _call(tool_name: str = name, **kwargs: Any) -> str:
            return call_mcp_tool(url, tool_name, kwargs)

        tools.append(
            StructuredTool.from_function(
                func=_call,
                name=name,
                description=description,
                args_schema=schema,
            )
        )

    return tools
