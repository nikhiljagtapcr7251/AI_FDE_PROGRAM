import instructor
from openai import OpenAI
from pydantic import BaseModel


class UserInfo(BaseModel):
    name: str
    age: int


client = instructor.from_openai(
    OpenAI(base_url="http://localhost:11434/v1", api_key="ollama"),
    mode=instructor.Mode.JSON,
)

user_info = client.chat.completions.create(
    model="gemma4:latest",
    response_model=UserInfo,
    messages=[
        {
            "role": "user",
            "content": "John Doe is 30 years old.",
        }
    ],
)

print(user_info.name)
print(user_info.age)