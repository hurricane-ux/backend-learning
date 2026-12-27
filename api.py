import requests
import json
# r = requests.get("https://v1.hitokoto.cn/", params={'c': 'd', 'max_length': 15})
# print(r.status_code)
# data = r.json()
# print("hitokoto:", data["hitokoto"])
# print("from:", data["from"])
# print("r.url:",r.url)
# r = requests.post("https://httpbin.org/post",json={"model": "demo","messages": [{"role": "user", "content": "Hello"}]})
# print(r.status_code)
# data =r.json()
# print(data["json"])
def add(x, y):
    return x + y

def multiply(x, y):
    return x*y

from env import deepseek_API_key

tools = {"add": add, "multiply": multiply}
prompt =""""
你是一个任务规划器,可用工具:
-add(a,b):两数相加
-multiply(a,b):两数相乘
 
任务:计算(3+5)*(2*4)+(10*100)
只输出这样的JSON,不要任何其他文字:
{"steps":[
         {"name":"a","tool":"divide","argS":"3,5","needs":[]}
         {"name":"b","tool":"add","args":"2,4","needs":[]}
        {"name":"c","tool":"mulyiply","args":"10,10","needs":[]}
        {"name":"d","tool":"multipy","args":null,"needs":[a,b]}
        {"name":"e","tool":"add","args":null,"needs":[d,c]}

]}

规则: 无依赖的步骤 args 填两个数、needs 填空列表;
有依赖的步骤 args 填 null、needs 填它要用哪些步骤的结果。
args 必须是包含两个数字的数组，例如 [3, 5]，不能写成字符串。
"""


url = "https://api.deepseek.com/chat/completions"
headers ={"Authorization": f"Bearer {deepseek_API_key} "}
r = requests.post(url,headers=headers,json={"model":"deepseek-chat",'messages':[{"role":"user","content":prompt}],
"response_format":{"type":"json_object"}   
                                         })

text=r.json()["choices"][0]['message']['content']
plan= json.loads(text)
steps = plan["steps"]
print(plan["steps"])
for step in steps:
    print(" ", step)
print()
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