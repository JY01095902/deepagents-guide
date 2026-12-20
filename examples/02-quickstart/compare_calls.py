"""离线对比四种调用。故意在事件循环里直接做同步调用，以展示阻塞。"""

import asyncio
import time

from langchain_core.runnables import RunnableGenerator


def generate(inputs):
    for _ in inputs:
        for word in ("上海", "有雨", "带伞"):
            time.sleep(0.4)
            yield word


async def generate_async(inputs):
    async for _ in inputs:
        for word in ("上海", "有雨", "带伞"):
            await asyncio.sleep(0.4)
            yield word


# 用同一段模拟回答排除网络波动，不需要 API Key。
demo = RunnableGenerator(generate, atransform=generate_async)


async def compare(mode):
    print(f"\n--- {mode} ---", flush=True)
    start = time.monotonic()

    def log(text):
        print(f"{time.monotonic() - start:.1f}s  {text}", flush=True)

    async def background():
        for _ in range(3):
            await asyncio.sleep(0.3)
            log("· 后台任务更新")

    task = asyncio.create_task(background())
    await asyncio.sleep(0)  # 先让后台任务启动计时
    log("开始请求")
    if mode == "invoke":
        log(demo.invoke("天气"))
    elif mode == "ainvoke":
        log(await demo.ainvoke("天气"))
    elif mode == "stream":
        for chunk in demo.stream("天气"):
            log(chunk)
    else:
        async for chunk in demo.astream("天气"):
            log(chunk)
    log("回答结束")
    await task


async def main():
    for mode in ("invoke", "ainvoke", "stream", "astream"):
        await compare(mode)


if __name__ == "__main__":
    asyncio.run(main())
