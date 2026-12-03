"""In-process teaching replay of selected MCP 2026-07-28 request shapes."""

import argparse
import json
from pathlib import Path


VERSION = "2026-07-28"
META = "io.modelcontextprotocol/"
ASSET = "crate-v3"
URI = f"assetqa://manifest/{ASSET}"
TOOL = "check_triangle_budget"
PROMPT = "review_asset_qa"
MANIFEST = {
    "asset_id": ASSET,
    "revision": "fixture-3",
    "triangle_count": 1200,
    "triangle_budget": 1000,
    "policy_revision": "toy-budget-1",
}
ASSET_ID_SCHEMA = {"type": "string", "pattern": "^[a-z0-9-]{1,32}$"}
TOOL_INFO = {
    "name": TOOL,
    "description": "Compare the stored triangle count with the stored budget.",
    "inputSchema": {
        "type": "object",
        "properties": {"asset_id": ASSET_ID_SCHEMA},
        "required": ["asset_id"],
        "additionalProperties": False,
    },
    "annotations": {"readOnlyHint": True},
}
RESOURCE_INFO = {"uri": URI, "name": ASSET, "mimeType": "application/json"}
PROMPT_INFO = {
    "name": PROMPT,
    "description": "Prepare a review of stored QA evidence.",
    "arguments": [{"name": "asset_id", "required": True}],
}


def json_text(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False)


def valid_asset_argument(arguments):
    if not isinstance(arguments, dict) or set(arguments) != {"asset_id"}:
        return False
    asset_id = arguments["asset_id"]
    return (
        isinstance(asset_id, str)
        and 1 <= len(asset_id) <= 32
        and all(char in "abcdefghijklmnopqrstuvwxyz0123456789-" for char in asset_id)
    )


class Server:
    def __init__(self):
        self.tool_executions = 0  # Observable test counter, unused by dispatch.
        self.routes = {
            "server/discover": self.discover,
            "resources/list": self.resources,
            "resources/read": self.read,
            "tools/list": self.tools,
            "tools/call": self.call,
            "prompts/list": self.prompts,
            "prompts/get": self.get_prompt,
        }

    def dispatch(self, request, scopes):
        # The transport adapter supplies scopes out of band. Wire metadata never grants them.
        if not isinstance(request, dict):
            return {"jsonrpc": "2.0", "error": {"code": -32600, "message": "Expected a request object"}}
        request_id = request.get("id")
        envelope = {"jsonrpc": "2.0"}
        if type(request_id) in (int, str):
            envelope["id"] = request_id

        def error(code, message, **data):
            detail = {"code": code, "message": message}
            if data:
                detail["data"] = data
            return {**envelope, "error": detail}

        method = request.get("method")
        if (
            request.get("jsonrpc") != "2.0"
            or "id" not in envelope
            or not isinstance(method, str)
        ):
            return error(-32600, "Expected a JSON-RPC request with a string or integer id")
        params = request.get("params")
        meta = params.get("_meta") if isinstance(params, dict) else None
        if not isinstance(meta, dict) or not isinstance(meta.get(META + "clientCapabilities"), dict):
            return error(-32602, "Missing or invalid client capabilities metadata")
        version = meta.get(META + "protocolVersion")
        if not isinstance(version, str):
            return error(-32602, "Missing or invalid protocol version metadata")
        if version != VERSION:
            return error(
                -32022, "Unsupported protocol version", supported=[VERSION], requested=version
            )
        if method not in self.routes:
            return error(-32601, "Method not found")
        result = self.routes[method](params, scopes)
        if "error" in result:
            return {**envelope, **result}
        server_info = {"name": "asset-qa-lab", "version": "1.0.0"}
        return {
            **envelope,
            "result": {
                "resultType": "complete",
                "_meta": {META + "serverInfo": server_info},
                **result,
            },
        }

    @staticmethod
    def discover(params, scopes):
        return {
            "supportedVersions": [VERSION],
            "capabilities": {"resources": {}, "tools": {}, "prompts": {}},
        }

    @staticmethod
    def resources(params, scopes):
        return {"resources": [RESOURCE_INFO] if "manifest:read" in scopes else []}

    @staticmethod
    def read(params, scopes):
        if not isinstance(params.get("uri"), str):
            return {"error": {"code": -32602, "message": "Resource URI must be a string"}}
        if "manifest:read" not in scopes or params["uri"] != URI:
            return {"error": {"code": -32602, "message": "Resource unavailable"}}
        return {"contents": [{"uri": URI, "mimeType": "application/json", "text": json_text(MANIFEST)}]}

    @staticmethod
    def tools(params, scopes):
        return {"tools": [TOOL_INFO] if "qa:run" in scopes else []}

    def call(self, params, scopes):
        if "qa:run" not in scopes:
            return {"error": {"code": 4403, "message": "Fixture policy denied this call"}}
        if params.get("name") != TOOL:
            return {"error": {"code": -32602, "message": "Unknown tool"}}
        arguments = params.get("arguments", {})
        if not isinstance(arguments, dict):
            return {"error": {"code": -32602, "message": "Tool arguments must be an object"}}
        if not valid_asset_argument(arguments):
            return {"isError": True, "content": [{"type": "text", "text": "Use a single valid asset_id"}]}
        if arguments["asset_id"] != ASSET:
            return {"isError": True, "content": [{"type": "text", "text": "Asset unavailable"}]}
        self.tool_executions += 1
        evidence = {
            "asset_id": ASSET,
            "revision": MANIFEST["revision"],
            "policy_revision": MANIFEST["policy_revision"],
            "triangle_count": MANIFEST["triangle_count"],
            "triangle_budget": MANIFEST["triangle_budget"],
            "within_budget": MANIFEST["triangle_count"] <= MANIFEST["triangle_budget"],
        }
        return {
            "isError": False,
            "structuredContent": evidence,
            "content": [{"type": "text", "text": json_text(evidence)}],
        }

    @staticmethod
    def prompts(params, scopes):
        return {"prompts": [PROMPT_INFO] if "prompt:read" in scopes else []}

    @staticmethod
    def get_prompt(params, scopes):
        arguments = params.get("arguments", {})
        if "prompt:read" not in scopes or params.get("name") != PROMPT:
            return {"error": {"code": -32602, "message": "Prompt unavailable"}}
        if not valid_asset_argument(arguments) or arguments["asset_id"] != ASSET:
            return {"error": {"code": -32602, "message": "Expected fixture asset_id"}}
        text = f"Summarize the recorded QA evidence for {ASSET}. List checks that lack evidence."
        return {"messages": [{"role": "user", "content": {"type": "text", "text": text}}]}


class Client:
    def __init__(self, server, scopes):
        self.server = server
        self.scopes = frozenset(scopes)
        self.next_id = 1
        self.trace = []

    def request(self, method, params=None, *, version=VERSION, extra_meta=None):
        request = {
            "jsonrpc": "2.0",
            "id": self.next_id,
            "method": method,
            "params": {
                **(params or {}),
                "_meta": {
                    **(extra_meta or {}),
                    META + "protocolVersion": version,
                    META + "clientCapabilities": {},
                    META + "clientInfo": {"name": "asset-workbench-lab", "version": "1.0.0"},
                },
            },
        }
        self.next_id += 1
        response = self.server.dispatch(json.loads(json_text(request)), self.scopes)
        response = json.loads(json_text(response))
        if response.get("jsonrpc") != "2.0" or response.get("id") != request["id"]:
            raise ValueError("Invalid response correlation")
        if ("result" in response) == ("error" in response):
            raise ValueError("Expected exactly one JSON-RPC result or error")
        self.trace.append({"request": request, "response": response})
        return response


def run_fixture():
    server = Server()
    reviewer = Client(server, {"manifest:read", "prompt:read", "qa:run"})
    viewer = Client(server, {"manifest:read"})
    asset_args = {"asset_id": ASSET}
    tool_params = {"name": TOOL, "arguments": asset_args}

    discovered = reviewer.request("server/discover")
    resources = reviewer.request("resources/list")
    manifest = reviewer.request("resources/read", {"uri": URI})
    tools = reviewer.request("tools/list")
    measured = reviewer.request("tools/call", tool_params)
    bad_input = reviewer.request("tools/call", {"name": TOOL, "arguments": {"asset_id": 7}})
    malformed_call = reviewer.request("tools/call", {"name": TOOL, "arguments": []})
    prompts = reviewer.request("prompts/list")
    # The fixture user selected the prompt explicitly; listing does not use the template.
    prompt = reviewer.request("prompts/get", {"name": PROMPT, "arguments": asset_args})
    unknown_version = reviewer.request("tools/list", version="1900-01-01")

    direct_read = viewer.request("resources/read", {"uri": URI})
    limited_tools = viewer.request("tools/list")
    denied = viewer.request("tools/call", tool_params, extra_meta={"lab.example/scopes": ["qa:run"]})
    missing_uri = viewer.request("resources/read", {"uri": "assetqa://manifest/unknown"})

    evidence = measured["result"]["structuredContent"]
    checks = {
        "discovery_reports_version_and_features": discovered["result"]["supportedVersions"] == [VERSION]
        and set(discovered["result"]["capabilities"]) == {"resources", "tools", "prompts"},
        "resource_list_and_read_agree": resources["result"]["resources"] == [RESOURCE_INFO]
        and json.loads(manifest["result"]["contents"][0]["text"]) == MANIFEST,
        "direct_read_without_discovery": direct_read["result"] == manifest["result"],
        "tool_success_can_report_failed_qa": tools["result"]["tools"] == [TOOL_INFO]
        and measured["result"]["isError"] is False
        and (evidence["triangle_count"], evidence["triangle_budget"], evidence["within_budget"]) == (1200, 1000, False),
        "invalid_argument_is_tool_error": bad_input["result"]["isError"] is True,
        "malformed_call_is_rpc_error": malformed_call["error"]["code"] == -32602,
        "prompt_returns_messages": prompts["result"]["prompts"] == [PROMPT_INFO]
        and prompt["result"]["messages"][0]["role"] == "user",
        "unsupported_version_identifies_supported_revision": unknown_version["error"]["code"] == -32022
        and unknown_version["error"]["data"]["supported"] == [VERSION],
        "hidden_tool_is_denied_even_when_named": limited_tools["result"]["tools"] == []
        and denied["error"]["code"] == 4403
        and server.tool_executions == 1,
        "unknown_uri_is_unavailable": missing_uri["error"]["code"] == -32602,
    }
    return {
        "fixture": "synthetic asset manifest",
        "protocol_profile": VERSION,
        "transport": "in-process JSON round trip",
        "tool_executions": server.tool_executions,
        "self_test_checks": checks,
        "reviewer_trace": reviewer.trace,
        "viewer_trace": viewer.trace,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = run_fixture()
    if args.self_test:
        failures = [name for name, passed in report["self_test_checks"].items() if not passed]
        if report != run_fixture():
            failures.append("fixture is deterministic")
        if failures:
            parser.exit(1, "Failed: " + ", ".join(failures) + "\n")
    if args.output:
        content = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False)
        args.output.write_bytes((content + "\n").encode("utf-8"))
    else:
        print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    if args.self_test and args.output:
        print(f"{len(report['self_test_checks'])} fixture checks passed; repeat report matched")


if __name__ == "__main__":
    main()
