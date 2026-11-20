import os
import yaml
from pathlib import Path

class Config:
   __default_app_config_file_name = (
        Path(__file__).resolve().parents[2]
        / "config"
        / "svepriser_configuration.yaml"
    )

   def __init__(self, cli_args=None):
        self.__cli_args = cli_args
        config_file = self.__cli_args.conf
        if config_file is None:
            config_file = self.__load_default_config()
      
        with open(config_file, 'r') as f:
            self.__config = yaml.safe_load(f)

        if self.__config is None or self.__config == {}:
            raise ValueError(f"Configuration file is empty: {config_file}")

   def __load_default_config(self):
        return str(self.__default_app_config_file_name)

   def get_config_param(self, key, default=None):
        if self.__config is None:
            return None
        # Ugly work-around to provide the config file path as a key in order to determine which config was loaded
        if key == "config_path":
            return str(self.__default_app_config_file_name)
        return self.__config.get(key, default)

   def get_cli_arg(self, key, default=None):
        if self.__cli_args is None:
            return default
        return getattr(self.__cli_args, key, default)