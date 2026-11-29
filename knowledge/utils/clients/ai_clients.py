from __future__ import annotations
import threading
from typing import Optional, TYPE_CHECKING
from dotenv import load_dotenv

from langchain_openai import ChatOpenAI
from openai import OpenAI
if TYPE_CHECKING:
    from pymilvus.model.hybrid import BGEM3EmbeddingFunction
from knowledge.utils.clients.base import BaseClientManager, logger

load_dotenv()


class AIClients(BaseClientManager):
    """AI 模型类客户端"""

    _openai_client: Optional[OpenAI] = None
    _openai_lock = threading.Lock()

    _openai_llm_response_text_client: Optional[ChatOpenAI] = None
    _openai_llm_response_text_lock = threading.Lock()

    _openai_llm_response_json_client: Optional[ChatOpenAI] = None
    _openai_llm_response_json_lock = threading.Lock()

    _bge_m3_client: Optional[BGEM3EmbeddingFunction] = None
    _bge_m3_lock = threading.Lock()

    _bge_reranker_client = None
    _bge_reranker_lock = threading.Lock()

    # ── VLM ──

    @classmethod
    def get_vlm_client(cls) -> OpenAI:
        return cls._get_or_create("_openai_client", cls._openai_lock, cls._create_vlm_client)

    @classmethod
    def _create_vlm_client(cls) -> OpenAI:
        try:
            api_key = cls._require_env("OPEN_API_KEY")
            base_url = cls._require_env("OPEN_API_BASE")
            client = OpenAI(api_key=api_key, base_url=base_url)
            logger.info("OpenAI 客户端初始化成功")

            return client

        except EnvironmentError:
            raise
        except Exception as e:
            logger.error("OpenAI 客户端创建失败")
            raise ConnectionError("OpenAI 连接失败") from None

    # ── LLM ──
    @classmethod
    def get_llm_client(cls, response_format: bool = True) -> ChatOpenAI:
        if response_format:
            return cls._get_or_create("_openai_llm_json_client", cls._openai_llm_response_json_lock,
                                      lambda: cls._create_llm_client(response_format))
        else:
            return cls._get_or_create("_openai_llm_text_client", cls._openai_llm_response_text_lock,
                                      lambda: cls._create_llm_client(response_format))

            # ── LLM ──

    @classmethod
    def _create_llm_client(cls, response_format) -> ChatOpenAI:
        try:
            api_key = cls._require_env("OPEN_API_KEY")
            base_url = cls._require_env("OPEN_API_BASE")
            model_name = cls._require_env('LLM_DEFAULT_MODEL')

            model_kwargs = {}
            if response_format:
                model_kwargs['response_format'] = {"type": "json_object"}

            llm_client = ChatOpenAI(
                model_name=model_name,
                temperature=0,
                openai_api_key=api_key,
                openai_api_base=base_url,
                model_kwargs=model_kwargs
            )
            logger.info(f"OpenAI LLM 客户端初始化成功")
            return llm_client

        except EnvironmentError:
            raise
        except Exception as e:
            raise ConnectionError("OpenAI 连接失败") from None

    # ── BGE-M3嵌入模型客户端 ──
    @classmethod
    def get_bge_m3_client(cls):
        return cls._get_or_create("_bge_m3_client", cls._bge_m3_lock, cls._create_bge_m3_client)

    @classmethod
    def _create_bge_m3_client(cls):
        """
        创建bge_m3 客户端
        Returns:
        """

        try:
            # 1. 获取环境变量
            model_name = cls._require_env('BGE_M3_PATH')
            device = cls._require_env('BGE_DEVICE')
            fp16_str = cls._require_env('BGE_FP16')

            fp16 = fp16_str.lower() in ("true", "1")
            # 2. 创建
            from pymilvus.model.hybrid import BGEM3EmbeddingFunction
            bge_m3_ef = BGEM3EmbeddingFunction(
                model_name=model_name,
                device=device,
                use_fp16=fp16
            )
            from knowledge.utils.clients.inference import reuse_embedding_probe
            return reuse_embedding_probe(bge_m3_ef)
        except EnvironmentError as e:
            raise

        except Exception as e:
            raise ConnectionError(f"BGE_M3嵌入模型客户端创建失败: {e}") from e

    # ── BGE-Reranker 重排序模型客户端 ──
    @classmethod
    def get_bge_m3_rerank_client(cls):
        return cls._get_or_create("_bge_reranker_client", cls._bge_reranker_lock,
                                  cls._create_bge_m3_rerank_client)

    @classmethod
    def _create_bge_m3_rerank_client(cls):
        """
        创建bge-reranker-large 重排序模型客户端
        Returns:
        """
        try:
            # 1. 获取环境变量
            model_name = cls._require_env('BGE_RERANKER_LARGE')
            device = cls._require_env('BGE_RERANKER_DEVICE')
            fp16_str = cls._require_env('BGE_RERANKER_FP16')

            use_fp16 = fp16_str.lower() in ("true", "1")

            # 2. 延迟导入FlagEmbedding: 未安装时不影响其他AI客户端的正常使用
            from FlagEmbedding import FlagReranker

            # 3. 创建
            reranker = FlagReranker(
                model_name_or_path=model_name,
                use_fp16=use_fp16,
                device=device
            )
            from knowledge.utils.clients.inference import reuse_reranker_probe
            return reuse_reranker_probe(reranker)
        except EnvironmentError:
            raise
        except Exception as e:
            raise ConnectionError(f"BGE-Reranker重排序模型客户端创建失败: {e}") from e


if __name__ == '__main__':
    # llm_client: ChatOpenAI = AIClients.get_llm_client()
    #
    # llm_response = llm_client.invoke("请您给我讲一个笑话，要求输出格式是一个json")
    #
    # llm_result = llm_response.content
    #
    # import json
    #
    # result = json.loads(llm_result)
    #
    # print(result)
    #
    print(AIClients.get_bge_m3_rerank_client())
