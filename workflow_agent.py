import requests
import json

# ---------- 1. 工具表 ----------
def add(x, y):
    return x + y

def multiply(x, y):
    return x * y

tools = {"add": add, "multiply": multiply}

# ---------- 2. 让模型生成计划 ----------
url = "https://api.deepseek.com/chat/completions"
headers = {"Authorization": "Bearer 你的key"}    # 把"你的key"换成自己的 key，末尾不要带空格

prompt = """
你是一个任务规划器。可用工具:
- add(a, b): 两数相加
- multiply(a, b): 两数相乘

任务: 计算 (3+5)*(2+4) + (10*10)

只输出这样的 JSON，不要任何其他文字:
{"steps": [
  {"name": "步骤名", "tool": "add或multiply", "args": [3, 5], "needs": []},
  {"name": "步骤名", "tool": "add或multiply", "args": null, "needs": ["依赖的步骤名"]}
]}

规则:
1. 无依赖的步骤: args 填两个数字的数组，needs 填空列表
2. 有依赖的步骤: args 填 null，needs 填它要用哪些步骤的结果
3. args 必须是数组，例如 [3, 5]，不能写成字符串 "3,5"
"""

r = requests.post(
    url,
    headers=headers,
    json={
        "model": "deepseek-chat",
        "messages": [{"role": "user", "content": prompt}],
        "response_format": {"type": "json_object"},
    },
)

if r.status_code != 200:
    print("请求失败:", r.status_code)
    print(r.text)
    exit()

text = r.json()["choices"][0]["message"]["content"]    # 模型的话，是一串文字
plan = json.loads(text)                                # 文字变成字典

steps = plan["steps"]

# 规范化: 模型有时把 args 写成字符串 "3,5"，这里统一转成 [3, 5]
for step in steps:
    if isinstance(step["args"], str):
        step["args"] = [int(x) for x in step["args"].split(",")]

print("模型给的计划:")
for step in steps:
    print(" ", step)
print()

# ---------- 3. 执行引擎 ----------
results = {}
q = []
indeg = {step["name"]: len(step["needs"]) for step in steps}
stopped = False

for step in steps:
    if indeg[step["name"]] == 0:
        q.append(step["name"])

while q:
    step_name = q.pop(0)
    for step in steps:
        if step["name"] == step_name:
            tool_name = step["tool"]
            if tool_name in tools:
                if step["args"] is not None:
                    args = step["args"]
                    results[step_name] = tools[tool_name](*args)
                    print(f"Step {step_name}: {tool_name}({args}) = {results[step_name]}")
                else:
                    need_results = [results[need] for need in step["needs"]]
                    results[step_name] = tools[tool_name](*need_results)
                    print(f"Step {step_name}: {tool_name}({need_results}) = {results[step_name]}")
            else:
                print(f"Tool {tool_name} is not available for step {step_name}")
                stopped = True
        if step_name in step["needs"]:
            indeg[step["name"]] -= 1
            if indeg[step["name"]] == 0:
                q.append(step["name"])
    if stopped:
        print("计划执行中止")
        break

print()
print("全部结果:", results)
