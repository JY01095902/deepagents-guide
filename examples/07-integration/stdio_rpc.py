"""教学用逐行 JSON-RPC 消息循环，只处理本地示例请求。"""

import json
import sys


def serve(dispatch):
    for line in sys.stdin:
        request = json.loads(line)
        if "id" not in request:
            continue
        response = {"jsonrpc": "2.0", "id": request["id"]}
        try:
            response["result"] = dispatch(request["method"], request.get("params", {}))
        except (ValueError, TypeError, KeyError) as exc:
            response["error"] = {"code": -32601 if isinstance(exc, KeyError) else -32602,
                                 "message": str(exc)}
        print(json.dumps(response), flush=True)
