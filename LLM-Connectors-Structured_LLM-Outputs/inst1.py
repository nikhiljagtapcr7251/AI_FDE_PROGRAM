import instructor
from openai import OpenAI
from pydantic import BaseModel


class User(BaseModel):
    name: str
    age: int


client = instructor.from_openai(
    OpenAI(base_url="http://localhost:11434/v1", api_key="ollama"),
    mode=instructor.Mode.JSON,
)

user = client.chat.completions.create(
    model="gemma4:latest",
    messages=[
        {"role": "user", "content": "Create a user"},
    ],
    response_model=User,
)

print(type(user))
print(user)