from pydantic import BaseModel
from pydantic_settings import BaseSettings

class RunConfig(BaseModel):
    host: str = '0.0.0.0'
    port: int = 8000

class ApiPrefix(BaseModel):
    prefix: str = '/api'

# https://pydantic.dev/docs/validation/latest/concepts/pydantic_settings/
class Setting(BaseSettings):
    run: RunConfig = RunConfig()
    api: ApiPrefix = ApiPrefix()

settings = Setting()