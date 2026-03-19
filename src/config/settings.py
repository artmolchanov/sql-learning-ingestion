from dataclasses import dataclass

@dataclass(slots=True)
class Settings:
    model_name: str = "gpt-5.4"
    model_provider: str = "adapter_stub"
    store_raw_model_io: bool = False
