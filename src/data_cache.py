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
        
        # ==================== 模拟持仓相关表 ====================
        
        # 模拟账户元数据表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS portfolio_meta (
                account_id TEXT PRIMARY KEY,
                account_name TEXT NOT NULL,
                initial_capital REAL NOT NULL,
                cash REAL NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        ''')
        
        # 持仓表 (当前活跃持仓)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS portfolio_positions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                account_id TEXT NOT NULL,
                stock_code TEXT NOT NULL,
                stock_name TEXT NOT NULL,
                narrative TEXT DEFAULT '',
                shares INTEGER NOT NULL,
                avg_cost REAL NOT NULL,
                current_price REAL DEFAULT 0,
                entry_date TEXT NOT NULL,
                last_update TEXT NOT NULL,
                max_price REAL DEFAULT 0,
                max_profit_pct REAL DEFAULT 0,
                batch_stage INTEGER DEFAULT 1,
                notes TEXT DEFAULT '',
                UNIQUE(account_id, stock_code)
            )
        ''')
        
        # 交易记录表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS portfolio_trades (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                account_id TEXT NOT NULL,
                trade_date TEXT NOT NULL,
                stock_code TEXT NOT NULL,
                stock_name TEXT NOT NULL,
                action TEXT NOT NULL,
                shares INTEGER NOT NULL,
                price REAL NOT NULL,
                amount REAL NOT NULL,
                narrative TEXT DEFAULT '',
                reason TEXT DEFAULT '',
                signal_score REAL DEFAULT 0,
                risk_level TEXT DEFAULT '',
                created_at TEXT NOT NULL
            )
        ''')
        
        # 每日快照表 (记录每日账户状态)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS portfolio_snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                account_id TEXT NOT NULL,
                snapshot_date TEXT NOT NULL,
                cash REAL NOT NULL,
                position_value REAL NOT NULL,
                total_value REAL NOT NULL,
                total_pnl REAL NOT NULL,
                total_pnl_pct REAL NOT NULL,
                position_count INTEGER NOT NULL,
                position_ratio REAL NOT NULL,
                positions_json TEXT DEFAULT '[]',
                alerts_json TEXT DEFAULT '[]',
                created_at TEXT NOT NULL,
                UNIQUE(account_id, snapshot_date)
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
    
    # ==================== 模拟持仓 CRUD ====================
    
    def save_portfolio_meta(self, account_id: str, account_name: str,
                            initial_capital: float, cash: float):
        """保存/更新账户元数据"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        now = datetime.now().isoformat()
        cursor.execute('''
            INSERT OR REPLACE INTO portfolio_meta
            (account_id, account_name, initial_capital, cash, created_at, updated_at)
            VALUES (?, ?, ?, ?, COALESCE(
                (SELECT created_at FROM portfolio_meta WHERE account_id = ?), ?
            ), ?)
        ''', (account_id, account_name, initial_capital, cash, account_id, now, now))
        conn.commit()
        conn.close()
    
    def get_portfolio_meta(self, account_id: str) -> Optional[Dict]:
        """获取账户元数据"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM portfolio_meta WHERE account_id = ?', (account_id,))
        row = cursor.fetchone()
        conn.close()
        if row:
            return {
                'account_id': row[0], 'account_name': row[1],
                'initial_capital': row[2], 'cash': row[3],
                'created_at': row[4], 'updated_at': row[5]
            }
        return None
    
    def save_position(self, account_id: str, position: Dict):
        """保存/更新单个持仓"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('''
            INSERT OR REPLACE INTO portfolio_positions
            (account_id, stock_code, stock_name, narrative, shares, avg_cost,
             current_price, entry_date, last_update, max_price, max_profit_pct,
             batch_stage, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            account_id,
            position['stock_code'], position['stock_name'],
            position.get('narrative', ''),
            position['shares'], position['avg_cost'],
            position.get('current_price', 0),
            position['entry_date'], position.get('last_update', datetime.now().strftime('%Y-%m-%d')),
            position.get('max_price', 0), position.get('max_profit_pct', 0),
            position.get('batch_stage', 1), position.get('notes', '')
        ))
        conn.commit()
        conn.close()
    
    def get_positions(self, account_id: str) -> List[Dict]:
        """获取账户所有活跃持仓"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('''
            SELECT stock_code, stock_name, narrative, shares, avg_cost,
                   current_price, entry_date, last_update, max_price, max_profit_pct,
                   batch_stage, notes
            FROM portfolio_positions WHERE account_id = ?
        ''', (account_id,))
        rows = cursor.fetchall()
        conn.close()
        return [{
            'stock_code': r[0], 'stock_name': r[1], 'narrative': r[2],
            'shares': r[3], 'avg_cost': r[4], 'current_price': r[5],
            'entry_date': r[6], 'last_update': r[7], 'max_price': r[8],
            'max_profit_pct': r[9], 'batch_stage': r[10], 'notes': r[11]
        } for r in rows]
    
    def delete_position(self, account_id: str, stock_code: str):
        """删除持仓（清仓时）"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('''
            DELETE FROM portfolio_positions 
            WHERE account_id = ? AND stock_code = ?
        ''', (account_id, stock_code))
        conn.commit()
        conn.close()
    
    def save_trade(self, account_id: str, trade: Dict):
        """保存交易记录"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO portfolio_trades
            (account_id, trade_date, stock_code, stock_name, action, shares,
             price, amount, narrative, reason, signal_score, risk_level, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            account_id,
            trade.get('trade_date', datetime.now().strftime('%Y-%m-%d')),
            trade['stock_code'], trade['stock_name'],
            trade['action'], trade['shares'],
            trade['price'], trade['amount'],
            trade.get('narrative', ''), trade.get('reason', ''),
            trade.get('signal_score', 0), trade.get('risk_level', ''),
            datetime.now().isoformat()
        ))
        conn.commit()
        conn.close()
    
    def get_trades(self, account_id: str, days: int = 30) -> List[Dict]:
        """获取交易记录"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        since = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d')
        cursor.execute('''
            SELECT trade_date, stock_code, stock_name, action, shares,
                   price, amount, narrative, reason, signal_score, risk_level, created_at
            FROM portfolio_trades 
            WHERE account_id = ? AND trade_date >= ?
            ORDER BY created_at DESC
        ''', (account_id, since))
        rows = cursor.fetchall()
        conn.close()
        return [{
            'trade_date': r[0], 'stock_code': r[1], 'stock_name': r[2],
            'action': r[3], 'shares': r[4], 'price': r[5], 'amount': r[6],
            'narrative': r[7], 'reason': r[8], 'signal_score': r[9],
            'risk_level': r[10], 'created_at': r[11]
        } for r in rows]
    
    def save_snapshot(self, account_id: str, snapshot: Dict):
        """保存每日快照"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('''
            INSERT OR REPLACE INTO portfolio_snapshots
            (account_id, snapshot_date, cash, position_value, total_value,
             total_pnl, total_pnl_pct, position_count, position_ratio,
             positions_json, alerts_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            account_id,
            snapshot['snapshot_date'],
            snapshot['cash'], snapshot['position_value'],
            snapshot['total_value'], snapshot['total_pnl'],
            snapshot['total_pnl_pct'], snapshot['position_count'],
            snapshot['position_ratio'],
            json.dumps(snapshot.get('positions', []), ensure_ascii=False),
            json.dumps(snapshot.get('alerts', []), ensure_ascii=False),
            datetime.now().isoformat()
        ))
        conn.commit()
        conn.close()
    
    def get_snapshots(self, account_id: str, days: int = 30) -> List[Dict]:
        """获取历史快照"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        since = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d')
        cursor.execute('''
            SELECT snapshot_date, cash, position_value, total_value,
                   total_pnl, total_pnl_pct, position_count, position_ratio,
                   positions_json, alerts_json
            FROM portfolio_snapshots
            WHERE account_id = ? AND snapshot_date >= ?
            ORDER BY snapshot_date ASC
        ''', (account_id, since))
        rows = cursor.fetchall()
        conn.close()
        return [{
            'snapshot_date': r[0], 'cash': r[1], 'position_value': r[2],
            'total_value': r[3], 'total_pnl': r[4], 'total_pnl_pct': r[5],
            'position_count': r[6], 'position_ratio': r[7],
            'positions': json.loads(r[8]) if r[8] else [],
            'alerts': json.loads(r[9]) if r[9] else []
        } for r in rows]
    
    def get_cache_stats(self) -> Dict:
        """获取缓存统计信息"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        stats = {}
        
        # 统计各表数据量
        tables = ['data_cache', 'narratives', 'limit_up_stocks', 'lhb_data', 
                  'concept_boards', 'trading_signals',
                  'portfolio_meta', 'portfolio_positions', 'portfolio_trades',
                  'portfolio_snapshots']
        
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
