import importlib.util
import inspect
from pathlib import Path

from app.config.settings import ToolsSettings
from app.tools.base import BaseTool
from app.types import ToolSpec

def get_tool_class_from_file(file_path: str):
    path = Path(file_path)
    module_name = path.stem

    spec = importlib.util.spec_from_file_location(module_name, file_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    for name, obj in inspect.getmembers(module, inspect.isclass):
        if obj.__module__ == module.__name__:
            if issubclass(obj, BaseTool) and obj is not BaseTool:
                return obj
                
    return None

def create_tools(config: ToolsSettings) -> tuple[dict[str, BaseTool], dict[str, dict[str, ToolSpec]]]:
    tools = {}
    tools_index = {}
    for category, category_settings in config:
        category_path = category_settings.path
        for tool_name, tool_setting in category_settings:
            if tool_name in ["path", "description"]:
                continue
                
            if tool_setting.enabled:
                tool_path = f"{category_path}/{tool_name}.py"
                cls_obj = get_tool_class_from_file(tool_path)
                if not cls_obj:
                    raise ImportError(f"Could not find BaseTool subclass in {tool_path}")
            
                if category not in tools_index:
                    tools_index[category] = {}

                tools[tool_name] = cls_obj(tool_setting)
                tools_index[category][tool_name] = ToolSpec(
                    name=tool_name,
                    description=tool_setting.description,
                    spec=tool_setting.spec
                )

    return tools, tools_index