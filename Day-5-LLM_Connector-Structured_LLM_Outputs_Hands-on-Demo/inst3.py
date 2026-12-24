import instructor
from openai import OpenAI
from pydantic import BaseModel


client = instructor.from_openai(
    OpenAI(base_url="http://localhost:11434/v1", api_key="ollama"),
    mode=instructor.Mode.JSON,
)


class User(BaseModel):
    name: str
    age: int


users = client.chat.completions.create_iterable(
    model="gemma4:latest",
    messages=[
        {"role": "user", "content": "Create 2 users with mexican names and ages between 30 and 50"},
    ],
    response_model=User,
)

for user in users:
    print(user)