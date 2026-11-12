import uvicorn
from src.shared.configuration import get_config

if __name__ == "__main__":
    configs = get_config()

    uvicorn.run(
        "src.api.app:app",
        host=configs.network.host,
        port=configs.network.port,
        reload=configs.network.reload,
        proxy_headers=configs.network.trust_proxy,
        forwarded_allow_ips="*" if configs.network.trust_proxy else None,
        workers=1,  # the scheduler and the unlocked vault key live in this process
    )
