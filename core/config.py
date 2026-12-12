from pydantic import BaseModel, Field, PostgresDsn, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

class RunConfig(BaseModel):
    host: str = '0.0.0.0'
    port: int = 8000

class ApiPrefix(BaseModel):
    prefix: str = '/api'

class DatabaseConfig(BaseModel):
    url: PostgresDsn
    echo: bool = False
    echo_pool: bool = False

class APIConfig(BaseModel):
    page_size: int = Field(default=20, ge=1)

# https://pydantic.dev/docs/validation/latest/concepts/pydantic_settings/
class Setting(BaseSettings):
    model_config = SettingsConfigDict(
        env_file='.env',
        case_sensitive=False, 
        env_nested_delimiter='__',
        env_prefix='APP_CONFIG__',
        extra='ignore'
    )
    run: RunConfig = RunConfig()
    api: ApiPrefix = ApiPrefix()
    pagination: APIConfig = APIConfig()
    db: DatabaseConfig

settings = Setting()