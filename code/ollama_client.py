from ollama import Client

import time

start = time.time()


client = Client(
  host='http://ollama:11434',
  headers={'x-some-header': 'some-value'}
)
response = client.chat(model='qwen3:8b', messages=[
  {
    'role': 'user',
    'content': 'Why is the sky blue?',
  },
])

print(response)

end = time.time()

print("time")
print(end - start)
