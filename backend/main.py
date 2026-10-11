import uvicorn
from src.shared.configuration import get_config

if __name__ == "__main__":
    configs = get_config()

    uvicorn.run(
        "src.api.app:app",
        host=configs.network.host,
        port=configs.network.port,
        reload=configs.network.reload,
    )
