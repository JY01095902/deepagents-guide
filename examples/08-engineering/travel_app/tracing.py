"""按请求启用本地运行树或 LangSmith 上传。"""

from contextlib import contextmanager
from uuid import UUID

from langchain_core.tracers.run_collector import RunCollectorCallbackHandler
from langchain_core.tracers.langchain import wait_for_all_tracers
from langsmith import Client, tracing_context


def print_tree(run, depth=0):
    duration = (run.end_time - run.start_time).total_seconds() * 1000 if run.end_time else None
    elapsed = f"{duration:.2f} ms" if duration is not None else "未结束"
    print(f"{'  ' * depth}{run.name} [{run.run_type}] {elapsed}")
    for child in run.child_runs:
        print_tree(child, depth + 1)


@contextmanager
def trace_request(mode, request_id, settings=None):
    cloud = mode == "smith"
    project = settings.project if cloud else None
    client = Client(api_key=settings.api_key, api_url=settings.endpoint,
                    workspace_id=settings.workspace_id) if cloud else None
    config = {"run_name": "hotel-check", "run_id": UUID(request_id),
              "metadata": {"request_id": request_id}, "tags": ["lesson-8.3"]}
    try:
        with tracing_context(enabled=cloud, client=client, project_name=project):
            if not mode:
                yield config
                return
            print("[Request ID]", request_id)
            if cloud:
                print("[LangSmith 目标]", project)
            collector = RunCollectorCallbackHandler()
            config["callbacks"] = [collector]
            try:
                yield config
            finally:
                for root in collector.traced_runs:
                    print("[Trace ID]", root.id)
                    print_tree(root)
    finally:
        if client is not None:
            wait_for_all_tracers()
            client.flush()
            client.close()
