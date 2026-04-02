# -*- coding: utf-8 -*-
"""
代理:https://jahttp.zhimaruanjian.com/getapi/

@desc: adata 请求工具类
@author: 1nchaos
@time:2023/3/30
@log: 封装请求次数
"""

import threading
import time
from collections import defaultdict
from urllib.parse import urlparse

import requests


class SunProxy(object):
    _data = {}
    _instance_lock = threading.Lock()

    def __init__(self):
        pass

    def __new__(cls, *args, **kwargs):
        if not hasattr(SunProxy, "_instance"):
            with SunProxy._instance_lock:
                if not hasattr(SunProxy, "_instance"):
                    SunProxy._instance = object.__new__(cls)

    @classmethod
    def set(cls, key, value):
        cls._data[key] = value

    @classmethod
    def get(cls, key):
        return cls._data.get(key)

    @classmethod
    def delete(cls, key):
        if key in cls._data:
            del cls._data[key]


class RateLimiter:
    """基于域名的频率限制器"""

    def __init__(self, default_limit=30, window_seconds=60):
        self.default_limit = default_limit
        self.window_seconds = window_seconds
        self.domain_limits = {}
        self.domain_requests = defaultdict(list)
        self._lock = threading.Lock()

    def set_limit(self, domain, limit):
        """设置指定域名的频率限制"""
        self.domain_limits[domain] = limit

    def get_limit(self, domain):
        """获取指定域名的频率限制"""
        return self.domain_limits.get(domain, self.default_limit)

    def acquire(self, domain):
        """获取请求许可，如果超过限制则等待"""
        with self._lock:
            now = time.time()
            limit = self.get_limit(domain)
            requests_list = self.domain_requests[domain]
            # 清理过期的请求记录
            cutoff = now - self.window_seconds
            while requests_list and requests_list[0] < cutoff:
                requests_list.pop(0)
            # 检查是否超过限制
            if len(requests_list) >= limit:
                # 计算需要等待的时间
                wait_time = requests_list[0] + self.window_seconds - now
                if wait_time > 0:
                    time.sleep(wait_time)
                    now = time.time()
            # 记录当前请求
            requests_list.append(now)


class SunRequests(object):
    def __init__(self, sun_proxy: SunProxy = None, rate_limit=30, rate_window=60) -> None:
        super().__init__()
        self.sun_proxy = sun_proxy
        self._rate_limiter = RateLimiter(default_limit=rate_limit, window_seconds=rate_window)

    def request(self, method='get', url=None, times=3, retry_wait_time=1588, proxies=None, wait_time=None, **kwargs):
        """
        简单封装的请求，参考requests，增加循环次数和次数之间的等待时间
        :param proxies: 代理配置
        :param method: 请求方法： get；post
        :param url: url
        :param times: 次数，int
        :param retry_wait_time: 重试等待时间，毫秒
        :param wait_time: 等待时间：毫秒；表示每个请求的间隔时间，在请求之前等待sleep，主要用于防止请求太频繁的限制。
        :param kwargs: 其它 requests 参数，用法相同
        :return: res
        """
        # 0. 频率限制检查
        if url:
            domain = urlparse(url).netloc
            self._rate_limiter.acquire(domain)
        # 1. 获取设置代理
        proxies = self.__get_proxies(proxies)
        # 2. 请求数据结果
        res = None
        for i in range(times):
            if wait_time:
                time.sleep(wait_time / 1000)
            res = requests.request(method=method, url=url, proxies=proxies, **kwargs)
            if res.status_code in (200, 404):
                return res
            time.sleep(retry_wait_time / 1000)
            if i == times - 1:
                return res
        return res

    def set_rate_limit(self, domain, limit):
        """
        设置指定域名的频率限制
        :param domain: 域名，例如 'api.example.com'
        :param limit: 每分钟最大请求次数
        """
        self._rate_limiter.set_limit(domain, limit)

    def set_default_rate_limit(self, limit):
        """
        设置默认的频率限制（对所有未单独设置的域名生效）
        :param limit: 每分钟最大请求次数
        """
        self._rate_limiter.default_limit = limit

    def __get_proxies(self, proxies):
        """
        获取代理配置
        """
        if proxies is None:
            proxies = {}
        is_proxy = SunProxy.get('is_proxy')
        ip = SunProxy.get('ip')
        proxy_url = SunProxy.get('proxy_url')
        if not ip and is_proxy and proxy_url:
            ip = requests.get(url=proxy_url).text.replace('\r\n', '') \
                .replace('\r', '').replace('\n', '').replace('\t', '')
        if is_proxy and ip:
            proxies = {'https': f"http://{ip}", 'http': f"http://{ip}"}
        return proxies


sun_requests = SunRequests()
