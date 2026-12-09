"""发票查验资产库：linsy_risk_asset_platform.invoice_verify_asset"""
import hashlib
import json
import logging
from datetime import datetime, timedelta
from typing import Any, Dict, Optional, Tuple

import pymysql

from config.invoice_verify_config import (
    INVOICE_VERIFY_CACHE_ENABLED,
    INVOICE_VERIFY_CACHE_DAYS,
    INVOICE_VERIFY_CACHE_DAYS_NORMAL,
    TERMINAL_VERIFY_STATES,
)

logger = logging.getLogger(__name__)

TABLE_NAME = 'invoice_verify_asset'


def build_cache_key(params: Dict[str, Any]) -> str:
    """与极速 API 入参一致的规范化 key"""
    normalized = {
        'code': str(params.get('code') or '').strip(),
        'number': str(params.get('number') or '').strip(),
        'date': str(params.get('date') or '').strip(),
        'totalfee': str(params.get('totalfee') or '').strip(),
        'extaxtotalfee': str(params.get('extaxtotalfee') or '').strip(),
        'checkcode': str(params.get('checkcode') or '').strip(),
        'sellercreditno': str(params.get('sellercreditno') or '').strip(),
    }
    raw = json.dumps(normalized, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()


def _amount_fingerprint(params: Dict[str, Any]) -> str:
    return str(params.get('totalfee') or params.get('extaxtotalfee') or '').strip()


def _parse_verify_state(api_result: Dict[str, Any]) -> Optional[int]:
    try:
        return int(api_result.get('state'))
    except (TypeError, ValueError):
        return None


class InvoiceAssetService:
    """全公司共享的发票查验资产"""

    def __init__(self):
        try:
            from config.database_config import ASSET_PLATFORM_DB_CONFIG
            self.db_config = ASSET_PLATFORM_DB_CONFIG
        except ImportError:
            self.db_config = {
                'host': '10.20.2.38',
                'user': 'root',
                'password': '11575',
                'database': 'linsy_risk_asset_platform',
                'charset': 'utf8mb4',
                'autocommit': True,
            }

    def _connect(self):
        try:
            return pymysql.connect(**self.db_config)
        except Exception as exc:
            logger.warning('发票资产库连接失败: %s', exc)
            return None

    @staticmethod
    def _row_to_record(row: dict) -> Dict[str, Any]:
        api_result = row.get('api_result')
        if isinstance(api_result, str):
            try:
                api_result = json.loads(api_result)
            except json.JSONDecodeError:
                api_result = {}
        verify_params = row.get('verify_params')
        if isinstance(verify_params, str):
            try:
                verify_params = json.loads(verify_params)
            except json.JSONDecodeError:
                verify_params = {}
        return {
            'cache_key': row.get('cache_key'),
            'verify_state': row.get('verify_state'),
            'api_result': api_result or {},
            'verify_params': verify_params or {},
            'last_verified_at': row.get('last_verified_at'),
            'first_verified_at': row.get('first_verified_at'),
            'hit_count': row.get('hit_count') or 0,
        }

    @staticmethod
    def _should_use_cache(record: Dict[str, Any]) -> bool:
        state = record.get('verify_state')
        last_at = record.get('last_verified_at')
        if not last_at:
            return False
        now = datetime.now()
        if isinstance(last_at, str):
            try:
                last_at = datetime.fromisoformat(last_at.replace('Z', ''))
            except ValueError:
                return False
        # 红冲/作废：事实已发生，命中资产库即不再调 API
        if state in TERMINAL_VERIFY_STATES:
            return True
        # 正常票：可能后续红冲，仅短期内复用缓存
        if state == 1:
            return now - last_at <= timedelta(days=INVOICE_VERIFY_CACHE_DAYS_NORMAL)
        return now - last_at <= timedelta(days=INVOICE_VERIFY_CACHE_DAYS)

    def lookup(self, params: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Optional[datetime]]:
        """
        查询可用缓存。
        返回 (api_result, last_verified_at) 或 (None, None)
        """
        if not INVOICE_VERIFY_CACHE_ENABLED:
            return None, None
        cache_key = build_cache_key(params)
        conn = self._connect()
        if not conn:
            return None, None
        try:
            with conn.cursor(pymysql.cursors.DictCursor) as cursor:
                cursor.execute(
                    f'SELECT * FROM `{TABLE_NAME}` WHERE cache_key = %s LIMIT 1',
                    (cache_key,),
                )
                row = cursor.fetchone()
            if not row:
                return None, None
            record = self._row_to_record(row)
            if not self._should_use_cache(record):
                return None, None
            self._record_hit(cache_key)
            last_at = record.get('last_verified_at')
            if isinstance(last_at, datetime):
                return record['api_result'], last_at
            return record['api_result'], None
        except Exception as exc:
            logger.warning('发票资产库查询失败: %s', exc)
            return None, None
        finally:
            conn.close()

    def _record_hit(self, cache_key: str):
        conn = self._connect()
        if not conn:
            return
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    f'''
                    UPDATE `{TABLE_NAME}`
                    SET hit_count = hit_count + 1, last_hit_at = NOW(), updated_at = NOW()
                    WHERE cache_key = %s
                    ''',
                    (cache_key,),
                )
        except Exception as exc:
            logger.warning('发票资产库命中计数失败: %s', exc)
        finally:
            conn.close()

    def save(
        self,
        params: Dict[str, Any],
        api_result: Dict[str, Any],
        *,
        task_id: str = '',
        operator: str = '',
    ) -> bool:
        if not INVOICE_VERIFY_CACHE_ENABLED:
            return False
        cache_key = build_cache_key(params)
        verify_state = _parse_verify_state(api_result)
        now = datetime.now()
        payload = {
            'cache_key': cache_key,
            'invoice_code': str(params.get('code') or '')[:32] or None,
            'invoice_number': str(params.get('number') or '')[:32],
            'invoice_date': str(params.get('date') or '')[:16],
            'amount_fingerprint': _amount_fingerprint(params)[:32] or None,
            'verify_state': verify_state,
            'seller': str(api_result.get('seller') or '')[:256] or None,
            'buyer': str(api_result.get('buyer') or '')[:256] or None,
            'totalfee': str(api_result.get('totalfee') or '')[:32] or None,
            'verifynum': str(api_result.get('verifynum') or '')[:16] or None,
            'verify_params': json.dumps(params, ensure_ascii=False),
            'api_result': json.dumps(api_result, ensure_ascii=False),
            'source_task_id': (task_id or '')[:64] or None,
            'verified_by': str(operator or '')[:64] or None,
            'now': now,
        }
        conn = self._connect()
        if not conn:
            return False
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    f'''
                    INSERT INTO `{TABLE_NAME}` (
                        cache_key, invoice_code, invoice_number, invoice_date,
                        amount_fingerprint, verify_state, seller, buyer, totalfee,
                        verifynum, verify_params, api_result, hit_count,
                        source_task_id, verified_by, first_verified_at, last_verified_at
                    ) VALUES (
                        %(cache_key)s, %(invoice_code)s, %(invoice_number)s, %(invoice_date)s,
                        %(amount_fingerprint)s, %(verify_state)s, %(seller)s, %(buyer)s, %(totalfee)s,
                        %(verifynum)s, %(verify_params)s, %(api_result)s, 0,
                        %(source_task_id)s, %(verified_by)s, %(now)s, %(now)s
                    )
                    ON DUPLICATE KEY UPDATE
                        invoice_code = VALUES(invoice_code),
                        invoice_number = VALUES(invoice_number),
                        invoice_date = VALUES(invoice_date),
                        amount_fingerprint = VALUES(amount_fingerprint),
                        verify_state = VALUES(verify_state),
                        seller = VALUES(seller),
                        buyer = VALUES(buyer),
                        totalfee = VALUES(totalfee),
                        verifynum = VALUES(verifynum),
                        verify_params = VALUES(verify_params),
                        api_result = VALUES(api_result),
                        source_task_id = VALUES(source_task_id),
                        verified_by = VALUES(verified_by),
                        last_verified_at = VALUES(last_verified_at),
                        updated_at = NOW()
                    ''',
                    payload,
                )
            return True
        except Exception as exc:
            logger.warning('发票资产库写入失败: %s', exc)
            return False
        finally:
            conn.close()


# 模块级单例，批处理内复用
_asset_service: Optional[InvoiceAssetService] = None


def get_invoice_asset_service() -> InvoiceAssetService:
    global _asset_service
    if _asset_service is None:
        _asset_service = InvoiceAssetService()
    return _asset_service
