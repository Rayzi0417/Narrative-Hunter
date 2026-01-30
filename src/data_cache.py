"""
本地数据缓存模块 - 使用SQLite存储获取的数据
避免重复网络请求，提高效率
"""
import sqlite3
import json
import pandas as pd
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, Dict, Any, List
import hashlib

class DataCache:
    """本地数据缓存管理器"""
    
    def __init__(self, db_path: str = "data/narrative_hunter.db"):
        """初始化数据库连接"""
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()
    
    def _init_db(self):
        """初始化数据库表结构"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # 通用数据缓存表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS data_cache (
                cache_key TEXT PRIMARY KEY,
                data_type TEXT NOT NULL,
                trade_date TEXT NOT NULL,
                data_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                expires_at TEXT,
                source TEXT
            )
        ''')
        
        # 叙事数据表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS narratives (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                trade_date TEXT NOT NULL,
                narrative_name TEXT NOT NULL,
                discovery_source TEXT,
                heat_score REAL,
                stock_count INTEGER,
                stocks_json TEXT,
                indicators_json TEXT,
                stage TEXT,
                created_at TEXT NOT NULL,
                UNIQUE(trade_date, narrative_name)
            )
        ''')
        
        # 涨停股数据表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS limit_up_stocks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                trade_date TEXT NOT NULL,
                stock_code TEXT NOT NULL,
                stock_name TEXT NOT NULL,
                limit_up_time TEXT,
                continuous_days INTEGER DEFAULT 1,
                change_pct REAL,
                turnover_rate REAL,
                amount REAL,
                concepts TEXT,
                created_at TEXT NOT NULL,
                UNIQUE(trade_date, stock_code)
            )
        ''')
        
        # 龙虎榜数据表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS lhb_data (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                trade_date TEXT NOT NULL,
                stock_code TEXT NOT NULL,
                stock_name TEXT NOT NULL,
                buy_amount REAL,
                sell_amount REAL,
                net_amount REAL,
                branch_name TEXT,
                is_lhasa INTEGER DEFAULT 0,
                is_famous INTEGER DEFAULT 0,
                famous_name TEXT,
                created_at TEXT NOT NULL
            )
        ''')
        
        # 概念板块数据表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS concept_boards (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                trade_date TEXT NOT NULL,
                concept_name TEXT NOT NULL,
                change_pct REAL,
                turnover_rate REAL,
                leading_stock TEXT,
                leading_stock_pct REAL,
                stock_count INTEGER,
                rank_position INTEGER,
                created_at TEXT NOT NULL,
                UNIQUE(trade_date, concept_name)
            )
        ''')
        
        # 交易信号表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS trading_signals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                trade_date TEXT NOT NULL,
                narrative_name TEXT NOT NULL,
                signal_type TEXT,
                signal_score REAL,
                nis_score REAL,
                edi_score REAL,
                ndw_score REAL,
                r0_value REAL,
                stage TEXT,
                risk_level TEXT,
                position_suggestion REAL,
                action TEXT,
                reason TEXT,
                created_at TEXT NOT NULL,
                UNIQUE(trade_date, narrative_name)
            )
        ''')
        
        conn.commit()
        conn.close()
    
    def _get_cache_key(self, data_type: str, trade_date: str, params: Dict = None) -> str:
        """生成缓存键"""
        key_str = f"{data_type}_{trade_date}"
        if params:
            key_str += "_" + hashlib.md5(json.dumps(params, sort_keys=True).encode()).hexdigest()[:8]
        return key_str
    
    def get_cached_data(self, data_type: str, trade_date: str, params: Dict = None) -> Optional[pd.DataFrame]:
        """获取缓存的数据"""
        cache_key = self._get_cache_key(data_type, trade_date, params)
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT data_json, expires_at FROM data_cache 
            WHERE cache_key = ?
        ''', (cache_key,))
        
        row = cursor.fetchone()
        conn.close()
        
        if row:
            data_json, expires_at = row
            # 检查是否过期
            if expires_at:
                if datetime.fromisoformat(expires_at) < datetime.now():
                    return None
            try:
                data = json.loads(data_json)
                return pd.DataFrame(data)
            except:
                return None
        return None
    
    def save_cached_data(self, data_type: str, trade_date: str, df: pd.DataFrame, 
                         params: Dict = None, expire_hours: int = 4, source: str = None):
        """保存数据到缓存"""
        if df is None or df.empty:
            return
        
        cache_key = self._get_cache_key(data_type, trade_date, params)
        data_json = df.to_json(orient='records', force_ascii=False)
        created_at = datetime.now().isoformat()
        expires_at = (datetime.now() + timedelta(hours=expire_hours)).isoformat()
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT OR REPLACE INTO data_cache 
            (cache_key, data_type, trade_date, data_json, created_at, expires_at, source)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (cache_key, data_type, trade_date, data_json, created_at, expires_at, source))
        
        conn.commit()
        conn.close()
    
    def save_narrative(self, trade_date: str, narrative: Dict):
        """保存叙事数据"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT OR REPLACE INTO narratives 
            (trade_date, narrative_name, discovery_source, heat_score, stock_count, 
             stocks_json, indicators_json, stage, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            trade_date,
            narrative.get('name', ''),
            narrative.get('source', ''),
            narrative.get('heat_score', 0),
            narrative.get('stock_count', 0),
            json.dumps(narrative.get('stocks', []), ensure_ascii=False),
            json.dumps(narrative.get('indicators', {}), ensure_ascii=False),
            narrative.get('stage', ''),
            datetime.now().isoformat()
        ))
        
        conn.commit()
        conn.close()
    
    def get_narratives(self, trade_date: str) -> List[Dict]:
        """获取某日的叙事数据"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT narrative_name, discovery_source, heat_score, stock_count, 
                   stocks_json, indicators_json, stage, created_at
            FROM narratives WHERE trade_date = ?
            ORDER BY heat_score DESC
        ''', (trade_date,))
        
        rows = cursor.fetchall()
        conn.close()
        
        narratives = []
        for row in rows:
            narratives.append({
                'name': row[0],
                'source': row[1],
                'heat_score': row[2],
                'stock_count': row[3],
                'stocks': json.loads(row[4]) if row[4] else [],
                'indicators': json.loads(row[5]) if row[5] else {},
                'stage': row[6],
                'created_at': row[7]
            })
        return narratives
    
    def save_limit_up_stocks(self, trade_date: str, stocks: List[Dict]):
        """保存涨停股数据"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        for stock in stocks:
            cursor.execute('''
                INSERT OR REPLACE INTO limit_up_stocks 
                (trade_date, stock_code, stock_name, limit_up_time, continuous_days,
                 change_pct, turnover_rate, amount, concepts, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                trade_date,
                stock.get('code', ''),
                stock.get('name', ''),
                stock.get('limit_up_time', ''),
                stock.get('continuous_days', 1),
                stock.get('change_pct', 0),
                stock.get('turnover_rate', 0),
                stock.get('amount', 0),
                stock.get('concepts', ''),
                datetime.now().isoformat()
            ))
        
        conn.commit()
        conn.close()
    
    def get_limit_up_stocks(self, trade_date: str) -> List[Dict]:
        """获取某日涨停股"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT stock_code, stock_name, limit_up_time, continuous_days,
                   change_pct, turnover_rate, amount, concepts
            FROM limit_up_stocks WHERE trade_date = ?
            ORDER BY continuous_days DESC, amount DESC
        ''', (trade_date,))
        
        rows = cursor.fetchall()
        conn.close()
        
        return [{
            'code': row[0],
            'name': row[1],
            'limit_up_time': row[2],
            'continuous_days': row[3],
            'change_pct': row[4],
            'turnover_rate': row[5],
            'amount': row[6],
            'concepts': row[7]
        } for row in rows]
    
    def save_trading_signal(self, trade_date: str, narrative_name: str, signal: Dict):
        """保存交易信号"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT OR REPLACE INTO trading_signals 
            (trade_date, narrative_name, signal_type, signal_score, nis_score, edi_score,
             ndw_score, r0_value, stage, risk_level, position_suggestion, action, reason, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            trade_date,
            narrative_name,
            signal.get('signal_type', ''),
            signal.get('signal_score', 0),
            signal.get('nis_score', 0),
            signal.get('edi_score', 0),
            signal.get('ndw_score', 0),
            signal.get('r0_value', 0),
            signal.get('stage', ''),
            signal.get('risk_level', ''),
            signal.get('position_suggestion', 0),
            signal.get('action', ''),
            signal.get('reason', ''),
            datetime.now().isoformat()
        ))
        
        conn.commit()
        conn.close()
    
    def get_trading_signals(self, trade_date: str) -> List[Dict]:
        """获取某日交易信号"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT narrative_name, signal_type, signal_score, nis_score, edi_score,
                   ndw_score, r0_value, stage, risk_level, position_suggestion, action, reason
            FROM trading_signals WHERE trade_date = ?
            ORDER BY signal_score DESC
        ''', (trade_date,))
        
        rows = cursor.fetchall()
        conn.close()
        
        return [{
            'narrative_name': row[0],
            'signal_type': row[1],
            'signal_score': row[2],
            'nis_score': row[3],
            'edi_score': row[4],
            'ndw_score': row[5],
            'r0_value': row[6],
            'stage': row[7],
            'risk_level': row[8],
            'position_suggestion': row[9],
            'action': row[10],
            'reason': row[11]
        } for row in rows]
    
    def get_cache_stats(self) -> Dict:
        """获取缓存统计信息"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        stats = {}
        
        # 统计各表数据量
        tables = ['data_cache', 'narratives', 'limit_up_stocks', 'lhb_data', 
                  'concept_boards', 'trading_signals']
        
        for table in tables:
            cursor.execute(f'SELECT COUNT(*) FROM {table}')
            stats[table] = cursor.fetchone()[0]
        
        # 最近更新时间
        cursor.execute('SELECT MAX(created_at) FROM data_cache')
        row = cursor.fetchone()
        stats['last_update'] = row[0] if row[0] else 'Never'
        
        conn.close()
        return stats
    
    def clear_expired(self):
        """清理过期缓存"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        now = datetime.now().isoformat()
        cursor.execute('DELETE FROM data_cache WHERE expires_at < ?', (now,))
        deleted = cursor.rowcount
        
        conn.commit()
        conn.close()
        return deleted


# 全局缓存实例
_cache_instance = None

def get_cache() -> DataCache:
    """获取全局缓存实例"""
    global _cache_instance
    if _cache_instance is None:
        _cache_instance = DataCache()
    return _cache_instance


if __name__ == "__main__":
    # 测试缓存模块
    cache = DataCache()
    print("缓存统计:", cache.get_cache_stats())
