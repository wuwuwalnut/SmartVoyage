"""和风天气 3 天预报接口冒烟测试。

运行前需在 .env 中配置 QWEATHER_API_KEY 与 QWEATHER_API_HOST。
"""
import requests

from config import Config


def main() -> None:
    conf = Config()
    url = f"https://{conf.weather_api_host}/v7/weather/3d"
    headers = {
        "X-QW-Api-Key": conf.weather_api_key,
        "Accept-Encoding": "gzip, deflate, br",
    }
    params = {"location": "101270101"}  # 成都
    response = requests.get(url, headers=headers, params=params, timeout=30)
    print(f"状态码: {response.status_code}")
    print("响应内容:")
    print(response.text)


if __name__ == "__main__":
    main()
