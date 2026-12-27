"""
===========================================================================================
                          和风天气 GeoAPI（城市搜索）调用封装
===========================================================================================
1. 需求
   第三方文档给出的 curl 示例：
       curl -X GET --compressed \
            -H 'Authorization: Bearer your_token' \
            'https://your-api-host/geo/v2/city/lookup?location=116.41%2C39.92'
   用 Python 的 requests 复现这次请求，并打印返回结果，用来测试接口是否连通。

2. 关键说明（实测踩坑记录）
   1) 鉴权方式：文档里的 "Authorization: Bearer <token>" 适用于 JWT 凭证；
      本项目 config.py 里配置的是「API KEY」凭证，和风要求 API KEY 放在
      X-QW-Api-Key 请求头中。实测用 Bearer 方式传 API KEY 会返回 401
      Unauthorized，换成 X-QW-Api-Key 后返回 200。
   2) location 参数：既可以是城市名（如 "北京"），也可以是经纬度
      "经度,纬度"（如 "116.41,39.92"），还可以是 LocationID（如 "101010100"）。
      注意经纬度是「经度在前、纬度在后」。
   3) 不要把参数手动拼进 URL，交给 requests 的 params 参数，它会自动做 URL 编码
      （例如逗号会编码成 %2C，和 curl 示例中的 %2C 效果一致）。

3. 思路步骤
   1) 从 config.Config 读取 API Host 与 API Key，凭证不写死在代码里
   2) 组装 X-QW-Api-Key 请求头
   3) 用 requests.get + params 发送 GET 请求
   4) 校验 HTTP 状态码与业务 code（和风成功时 code == "200"）
   5) 打印格式化后的 JSON，便于人工核对
===========================================================================================
"""

import json
import os
import sys

import requests

# 把当前文件所在目录加入模块搜索路径，
# 这样无论从哪个工作目录运行脚本，都能正常导入同目录下的 config.py
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from config import Config

# Windows 控制台默认是 GBK 编码，直接打印中文容易乱码或报 UnicodeEncodeError，
# 这里把标准输出统一改成 UTF-8（仅影响当前进程，不影响其他程序）
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# 读取项目配置：和风天气的 API Host 与 API KEY 都在 config.py 里维护
config = Config()

# 和风天气的 API Host 是每个账号/项目独立的（形如 xxxxxx.re.qweatherapi.com），
# 不是公共域名 geoapi.qweather.com，用错 Host 也会返回 401
API_HOST = config.weather_api_host

# API KEY 凭证，请求时放在 X-QW-Api-Key 请求头中
API_KEY = config.weather_api_key

# 网络请求超时时间（秒），防止接口异常时程序无限等待
TIMEOUT = 10

# 测试用的查询位置：北京天安门的经纬度（经度,纬度）
TEST_LOCATION = "天河"


def get_city_lookup(location: str = TEST_LOCATION) -> dict:
    """
    调用和风天气城市搜索接口（GeoAPI v2），根据城市名/经纬度/LocationID 查询城市信息。

    :param location: 查询位置，支持城市名、经纬度（经度,纬度）或 LocationID
    :return: 接口返回的 JSON 字典；成功时 code 为字符串 "200"，数据在 location 字段里
    :raises requests.HTTPError: HTTP 状态码不是 200 时抛出
    :raises requests.RequestException: 网络异常、超时时抛出
    """
    # 1. 拼接接口地址：只拼到 /geo/v2/city/lookup，查询参数不要手写进 URL
    url = f"https://{API_HOST}/geo/v2/city/lookup"

    # 2. 请求头。文档示例的 Authorization: Bearer 是 JWT 鉴权方式；
    #    我们用的是 API KEY，所以按和风文档使用 X-QW-Api-Key
    headers = {
        "X-QW-Api-Key": API_KEY,
    }

    # 3. 查询参数：requests 会自动把 "116.41,39.92" 编码成 "116.41%2C39.92"
    params = {
        "location": location,
    }

    # 4. 发送 GET 请求。
    #    curl 里的 --compressed 表示“接受压缩响应并自动解压”，
    #    requests 默认就会发送 Accept-Encoding 并自动解压 gzip/deflate，无需特殊处理
    response = requests.get(url, headers=headers, params=params, timeout=TIMEOUT)

    # 5. 先检查 HTTP 状态码
    if response.status_code != 200:
        # 出错时和风通常返回 JSON，例如 {"error": {"status": 401, "title": "Unauthorized"}}
        print(f"[请求失败] HTTP 状态码: {response.status_code}")
        print(response.text)
        # 抛出异常，让调用方明确知道失败了，而不是拿到空结果继续往下执行
        response.raise_for_status()

    # 6. 把响应体解析成 Python 字典
    data = response.json()

    # 7. 再检查业务状态码：和风成功时是 {"code": "200", "location": [...]}
    #    注意这里的 code 是字符串 "200"，不是数字 200
    if data.get("code") != "200":
        print(f"[业务失败] code={data.get('code')}, 返回内容: {data}")
        return data

    return data


def main():
    """命令行测试入口：查询北京天安门坐标对应的城市信息并打印结果。"""
    print(f"请求地址: https://{API_HOST}/geo/v2/city/lookup?location={TEST_LOCATION}")

    result = get_city_lookup(TEST_LOCATION)

    # ensure_ascii=False：中文按原样输出，不转成 \uXXXX 转义
    print("接口返回结果:")
    print(json.dumps(result, ensure_ascii=False, indent=4))

    # 简单取几个字段，验证返回的数据结构是否符合预期
    if result.get("code") == "200":
        loc = result["location"][0]
        print(
            f"\n解析结果: 城市={loc.get('name')}, 区域ID={loc.get('id')}, "
            f"所属地区={loc.get('adm1')}/{loc.get('adm2')}, 时区={loc.get('tz')}"
        )


if __name__ == "__main__":
    main()
