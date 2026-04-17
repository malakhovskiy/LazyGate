import yaml
from pathlib import Path
from dataclasses import dataclass
from typing import Dict, Optional

@dataclass
class ProfileConfig:
    threshold_gpu_percent: float
    max_tokens_modifier: float
    system_prompt_append: str

@dataclass
class HardwareConfig:
    check_interval_ms: int
    mock_mode: bool
    mock_pattern: str

class AppConfig:
    def __init__(self, config_path: str = "config.yaml"):
        # Load configuration from yaml
        with open(config_path, "r") as f:
            raw_config = yaml.safe_load(f)
            
        hardware = raw_config.get("hardware", {})
        self.hardware = HardwareConfig(
            check_interval_ms=hardware.get("check_interval_ms", 500),
            mock_mode=hardware.get("mock_mode", False),
            mock_pattern=hardware.get("mock_pattern", "sine")
        )
        
        self.profiles: Dict[str, ProfileConfig] = {}
        for name, data in raw_config.get("profiles", {}).items():
            self.profiles[name] = ProfileConfig(
                threshold_gpu_percent=float(data.get("threshold_gpu_percent", 0.0)),
                max_tokens_modifier=float(data.get("max_tokens_modifier", 1.0)),
                system_prompt_append=data.get("system_prompt_append", "")
            )
            
    def get_active_profile(self, current_load: float) -> ProfileConfig:
        """Finds the most restrictive applicable profile based on current GPU load."""
        # Sort profiles by threshold descending
        sorted_profiles = sorted(self.profiles.values(), key=lambda p: p.threshold_gpu_percent, reverse=True)
        for profile in sorted_profiles:
            if current_load >= profile.threshold_gpu_percent:
                return profile
        
        # Fallback to the lowest threshold profile (or default safely) if none apply
        return sorted_profiles[-1] if sorted_profiles else ProfileConfig(0.0, 1.0, "")

# Instantiated globally for easy access
config = AppConfig()
