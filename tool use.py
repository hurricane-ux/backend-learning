def add(a,b):
    return a+b
def multiply(a,b):
    return a*b
tools = {
    "add":add,
    "multiply":multiply
}
tool_name=input("Enter the tool name  ")
x = int(input("Enter the first number: "))
y = int(input("Enter the second number: "))
if tool_name in tools:
    result = tools[tool_name](x,y)
    print(f"The result of {tool_name} is: {result}")
else:
    print("tool is not available")