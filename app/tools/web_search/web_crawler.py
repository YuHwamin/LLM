import asyncio
import httpx

from app.tools.base import BaseTool
from app.config.settings import ToolWebCrawlingSettings

class WebCrawler(BaseTool):
    def __init__(self, config: ToolWebCrawlingSettings):
        self.config: ToolWebCrawlingSettings = config
        self.exclude = "".join([f" -site:{url}" for url in self.config.serpapi.exclude])
        self._client: httpx.AsyncClient = None

    async def _get_client(self) -> httpx.AsyncClient:
        if not self._client or self._client.is_closed:
            self._client = httpx.AsyncClient(
                timeout=self.config.httpx.timeout,
                limits=httpx.Limits(
                    max_connections=self.config.httpx.max_connections,
                    max_keepalive_connections=self.config.httpx.max_keepalive_connections,
                )
            )
        
        return self._client

    async def fetch_jina_content(self, url):
        if not url:
            return ""
        
        client = await self._get_client()
        jina_url = f"{self.config.jina.url_prefix}{url}"

        headers = {
            "X-Return-Format": "text"
        }

        try:
            response = await client.get(jina_url, headers=headers)
            response.raise_for_status()
            return response.text
        except Exception:
            return ""

    async def run(self, query: str, num: int) -> str:
        client = await self._get_client()
        num = min(3, num)
        params = {
            "q": query + self.exclude,
            "api_key": self.config.serpapi.api_key,
            "engine": "google",
            "num": num,
        }

        response = await client.get(self.config.serpapi.endpoint, params=params)
        response.raise_for_status()
        data = response.json()
        with open("test/serpapi.txt", "w", encoding='utf-8') as f:
            f.write(response.text)

        organic_results = data.get("organic_results", [])
        if not organic_results:
            return ""
        organic_results = organic_results[:num]
        tasks = [self.fetch_jina_content(item.get('link')) for item in organic_results]
        contents = await asyncio.gather(*tasks)

        final_output = []
        for i, (item, content) in enumerate(zip(organic_results, contents), 1):
            source_block = (
                f"Source [{i}]\n"
                f"Link: {item.get('link')}\n"
                f"Content: {content.strip() if content.strip() else item.get('snippet')}\n"
                "--------------------------------------"
            )
            final_output.append(source_block)
            with open(f"test/{i}.txt", "w", encoding='utf-8') as f:
                f.write(item.get('link') + "\n")
                f.write(content.strip())
        return "\n\n".join(final_output)