from pydantic_settings import BaseSettings
from dotenv import load_dotenv

load_dotenv()


class Settings(BaseSettings):
    anthropic_api_key: str = ""
    jiuwenswarm_ws_url: str = "ws://localhost:19000/ws"
    openclaw_ws_url: str = "ws://localhost:18789/ws"
    openclaw_gateway_token: str = ""           # OPENCLAW_GATEWAY_TOKEN — leave blank if none
    openclaw_session_key: str = "agent:main:main"  # OPENCLAW_SESSION_KEY
    openclaw_agent_id: str = ""                # Optional: specific agent ID to route to
    openclaw_model: str = ""                   # Optional: model override (e.g., "anthropic/claude-sonnet-4.5")
    ws_timeout: int = 1800  # seconds
    # One stable session id for the whole planning flow — every request reuses it,
    # so later steps can reference earlier context. Parallelism comes from team
    # mode (the server spawns members within this session), not from parallel pages.
    jiuwenswarm_session_id: str = "tripwise"
    # agent | agent.fast | team | code.normal (approval-gated *.plan modes are auto-mapped)
    default_jiuwenswarm_mode: str = "agent"
    # openJiuwen Native (in-process openjiuwen SDK agent)
    openjiuwen_model: str = "deepseek-chat"
    openjiuwen_base_url: str = "https://api.deepseek.com/anthropic"
    openjiuwen_api_key: str = ""  # falls back to ANTHROPIC_API_KEY / DEEPSEEK_API_KEY
    # Bind address: "127.0.0.1" is localhost-only (safe default). Hosted/Docker
    # deployments set HOST=0.0.0.0 explicitly; use an access password if exposing
    # the app on a network.
    host: str = "127.0.0.1"
    port: int = 3025

    # Default result counts for each planning step (user can override via Settings UI)
    default_num_destinations: int = 2
    default_num_flights: int = 2
    default_num_hotels: int = 2
    default_num_car_rentals: int = 2
    default_num_attractions: int = 2

    # UI options
    show_agent_timer: bool = True

    # Logging: print full prompts and raw JiuwenSwarm events to stdout
    verbose_logs: bool = False

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
