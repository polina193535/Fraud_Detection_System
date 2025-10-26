from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
from loguru import logger
from app.db.db import SessionLocal
from app.db.models import Rule, RuleType
import pickle
import os

class BaseRule:
    def __init__(self, rule_id: str, name: str, active: bool, params: dict):
        self.rule_id = rule_id
        self.name = name
        self.active = active
        self.params = params or {}

    def apply(self, tx: Dict[str, Any], history: Optional[List[Dict[str, Any]]] = None) -> Optional[dict]:
        raise NotImplementedError


class ThresholdRule(BaseRule):
    def apply(self, tx: dict, history=None) -> Optional[dict]:
        field = self.params.get("field", "amount")
        op = self.params.get("op", ">")
        threshold = self.params.get("threshold", 0)
        value = tx.get(field, 0)
        try:
            # Безопасное сравнение без eval
            if op == ">":
                triggered = float(value) > float(threshold)
            elif op == ">=":
                triggered = float(value) >= float(threshold)
            elif op == "<":
                triggered = float(value) < float(threshold)
            elif op == "<=":
                triggered = float(value) <= float(threshold)
            elif op == "==":
                triggered = float(value) == float(threshold)
            elif op == "!=":
                triggered = float(value) != float(threshold)
            else:
                triggered = False
            
            if triggered:
                return {"rule_id": self.rule_id, "rule_name": self.name, "reason": f"{field} {op} {threshold}"}
        except (ValueError, TypeError) as e:
            logger.warning(f"ThresholdRule error: {e}")
        return None


class PatternRule(BaseRule):
    def apply(self, tx: dict, history: Optional[List[dict]] = None) -> Optional[dict]:
        if not history:
            history = []
        field = self.params.get("field", "amount")
        count = self.params.get("count", 3)
        window_sec = self.params.get("window_sec", 60)
        threshold = self.params.get("threshold", 1000)
        
        timestamp_str = tx.get("timestamp")
        if not timestamp_str:
            now = datetime.now()
        else:
            now = datetime.fromisoformat(timestamp_str) if isinstance(timestamp_str, str) else timestamp_str

        recent = []
        for t in history:
            ts = t.get("timestamp")
            # normalize timestamp: parse ISO strings, skip None or invalid values
            if isinstance(ts, str):
                try:
                    ts = datetime.fromisoformat(ts)
                except Exception as e:
                    logger.warning(f"PatternRule: ignoring history item with invalid timestamp '{ts}': {e}")
                    continue
            if ts is None:
                # skip entries without timestamp
                continue
            if not isinstance(ts, datetime):
                try:
                    ts = datetime.fromtimestamp(float(ts))
                except Exception as e:
                    logger.warning(f"PatternRule: ignoring history item with unparseable timestamp '{ts}': {e}")
                    continue
            if ts >= now - timedelta(seconds=window_sec) and t.get(field, 0) <= threshold:
                recent.append(t)
        
        recent.append(tx)
        if len(recent) >= count:
            return {
                "rule_id": self.rule_id,
                "rule_name": self.name,
                "reason": f"{count} transactions <= {threshold} in {window_sec}s"
            }
        return None


class CompositeRule(BaseRule):
    def __init__(
        self,
        rule_id: str,
        name: str,
        active: bool,
        params: dict,
        rules_lookup: Optional[Dict[str, BaseRule]] = None
    ):
        super().__init__(rule_id, name, active, params)
        self.rules_lookup = rules_lookup or {}

    def apply(self, tx: dict, history=None) -> Optional[dict]:
        operator = self.params.get("operator", "AND")
        rule_ids = self.params.get("rules", [])
        results = []
        
        for rid in rule_ids:
            rule = self.rules_lookup.get(str(rid))
            if not rule:
                logger.warning(f"CompositeRule: rule {rid} not found in lookup")
                continue
            res = rule.apply(tx, history)
            results.append(bool(res))
        
        if operator == "AND" and all(results):
            return {"rule_id": self.rule_id, "rule_name": self.name, "reason": "Composite AND triggered"}
        if operator == "OR" and any(results):
            return {"rule_id": self.rule_id, "rule_name": self.name, "reason": "Composite OR triggered"}
        if operator == "NOT" and not any(results):
            return {"rule_id": self.rule_id, "rule_name": self.name, "reason": "Composite NOT triggered"}
        return None



class MLRule(BaseRule):
    _model_cache = {}  # Кеш загруженных моделей
    
    def __init__(self, rule_id: str, name: str, active: bool, params: dict):
        super().__init__(rule_id, name, active, params)
        self.model_path = params.get("model_path", "app/static/fraud_model_v1.pkl")
        self.threshold = float(params.get("threshold", 0.7))
        self._load_model()
    
    def _load_model(self):
        """Загружает ML-модель из файла с кешированием"""
        if self.model_path in MLRule._model_cache:
            self.model_data = MLRule._model_cache[self.model_path]
            logger.info(f"ML model loaded from cache: {self.model_path}")
            return
        
        try:
            if not os.path.exists(self.model_path):
                logger.error(f"Model file not found: {self.model_path}")
                self.model_data = None
                return
            
            with open(self.model_path, 'rb') as f:
                self.model_data = pickle.load(f)
            
            MLRule._model_cache[self.model_path] = self.model_data
            logger.info(f"ML model loaded: {self.model_path}, version: {self.model_data.get('version', 'unknown')}")
        except Exception as e:
            logger.exception(f"Error loading ML model from {self.model_path}: {e}")
            self.model_data = None
    
    def _extract_features(self, tx: dict) -> list:
        """Извлекает признаки из транзакции для модели"""
        amount = float(tx.get("amount", 0))
        
        # Извлекаем час и день недели из timestamp
        timestamp_str = tx.get("timestamp")
        if timestamp_str:
            try:
                dt = datetime.fromisoformat(timestamp_str) if isinstance(timestamp_str, str) else timestamp_str
                hour_of_day = dt.hour
                is_weekend = 1 if dt.weekday() >= 5 else 0
            except:
                hour_of_day = 12
                is_weekend = 0
        else:
            hour_of_day = 12
            is_weekend = 0
        
        # Упрощенная "возраст аккаунта" (рандомно для демо)
        account_age_days = 365  # TODO: можно вычислять реально из БД
        
        return [amount, hour_of_day, is_weekend, account_age_days]
    
    def apply(self, tx: dict, history=None) -> Optional[dict]:
        if not self.model_data:
            logger.warning("ML model not loaded, skipping rule")
            return None
        
        try:
            # Извлекаем признаки
            features = self._extract_features(tx)
            
            # Нормализуем с помощью scaler
            model = self.model_data['model']
            scaler = self.model_data['scaler']
            features_scaled = scaler.transform([features])
            
            # Получаем вероятность мошенничества
            fraud_probability = model.predict_proba(features_scaled)[0][1]
            
            logger.info(f"ML prediction: {fraud_probability:.4f}, threshold: {self.threshold}")
            
            if fraud_probability > self.threshold:
                return {
                    "rule_id": self.rule_id,
                    "rule_name": self.name,
                    "reason": f"ML fraud probability {fraud_probability:.2f} > {self.threshold}",
                    "ml_score": fraud_probability,
                    "model_version": self.model_data.get('version', 'unknown')
                }
        except Exception as e:
            logger.exception(f"Error in ML rule: {e}")
        
        return None


class RulesEngine:
    def __init__(self, rules: Optional[List[BaseRule]] = None):
        self.rules: List[BaseRule] = rules or []
        self.rules_by_id: Dict[str, BaseRule] = {}
        if not rules:
            self.load_from_db()

    def load_from_db(self):
        """Загружает активные правила из PostgreSQL"""
        db = SessionLocal()
        try:
            db_rules = db.query(Rule).filter(Rule.active == True).order_by(Rule.created_at).all()
            logger.info(f"Loading {len(db_rules)} active rules from DB")
            
            # Сначала загружаем все простые правила
            temp_rules = {}
            for r in db_rules:
                if r.type == RuleType.THRESHOLD:
                    rule = ThresholdRule(str(r.id), r.name, r.active, r.params)
                elif r.type == RuleType.PATTERN:
                    rule = PatternRule(str(r.id), r.name, r.active, r.params)
                elif r.type == RuleType.ML:
                    rule = MLRule(str(r.id), r.name, r.active, r.params)
                elif r.type == RuleType.COMPOSITE:
                    # Composite создадим после загрузки всех остальных
                    continue
                else:
                    logger.warning(f"Unknown rule type: {r.type}")
                    continue
                temp_rules[str(r.id)] = rule
            
            # Теперь загружаем Composite правила с lookup
            for r in db_rules:
                if r.type == RuleType.COMPOSITE:
                    rule = CompositeRule(str(r.id), r.name, r.active, r.params, rules_lookup=temp_rules)
                    temp_rules[str(r.id)] = rule
            
            self.rules = list(temp_rules.values())
            self.rules_by_id = temp_rules
            logger.info(f"Loaded {len(self.rules)} rules: {[r.name for r in self.rules]}")
        except Exception as e:
            logger.exception(f"Error loading rules from DB: {e}")
        finally:
            db.close()

    def reload(self):
        """Hot-reload правил без перезапуска"""
        logger.info("Reloading rules from DB...")
        self.load_from_db()

    def apply_rules(self, tx: Dict[str, Any], history: Optional[List[Dict[str, Any]]] = None) -> List[dict]:
        """Применяет все активные правила к транзакции"""
        results = []
        for rule in self.rules:
            try:
                res = rule.apply(tx, history)
                if res:
                    logger.info(f"Rule triggered: {rule.name} (id={rule.rule_id})")
                    results.append(res)
            except Exception as e:
                logger.exception(f"Error applying rule {rule.name}: {e}")
        return results


# Глобальный экземпляр engine для использования в воркерах
engine = RulesEngine()