"""
Alert Engine Module
Manages rule-based alerts for trading signals
"""

import logging
from typing import Dict, List, Optional
from datetime import datetime
import uuid

logger = logging.getLogger(__name__)

class AlertEngine:
    """Manages alert rules and triggers"""
    
    def __init__(self):
        self.rules: Dict[str, Dict] = {}
        self.triggers: List[Dict] = []
        self.max_triggers = 1000  # Keep last 1000 triggers
    
    def add_rule(self, rule: Dict) -> str:
        """
        Add an alert rule
        
        Rule format:
        {
            "name": "High Z-Score",
            "condition": "z_score > 2.0",
            "metric": "z_score",
            "operator": ">",
            "threshold": 2.0,
            "enabled": True
        }
        """
        rule_id = str(uuid.uuid4())
        
        # Validate rule
        required_fields = ["name", "metric", "operator", "threshold"]
        for field in required_fields:
            if field not in rule:
                raise ValueError(f"Missing required field: {field}")
        
        # Add default values
        rule.setdefault("enabled", True)
        rule.setdefault("created_at", datetime.utcnow().isoformat())
        
        self.rules[rule_id] = rule
        logger.info(f"Added alert rule: {rule['name']} (ID: {rule_id})")
        
        return rule_id
    
    def remove_rule(self, rule_id: str):
        """Remove an alert rule"""
        if rule_id not in self.rules:
            raise ValueError(f"Rule not found: {rule_id}")
        
        rule = self.rules.pop(rule_id)
        logger.info(f"Removed alert rule: {rule['name']} (ID: {rule_id})")
    
    def get_rules(self) -> Dict[str, Dict]:
        """Get all alert rules"""
        return self.rules
    
    def check_alerts(self, analytics: Dict):
        """Check if any alert rules are triggered by current analytics"""
        if analytics.get("status") != "success":
            return
        
        for rule_id, rule in self.rules.items():
            if not rule.get("enabled", True):
                continue
            
            metric_value = self._extract_metric(analytics, rule["metric"])
            
            if metric_value is None:
                continue
            
            triggered = self._evaluate_condition(
                metric_value,
                rule["operator"],
                rule["threshold"]
            )
            
            if triggered:
                self._trigger_alert(rule_id, rule, metric_value, analytics)
    
    def _extract_metric(self, analytics: Dict, metric_name: str) -> Optional[float]:
        """Extract metric value from analytics data"""
        try:
            # Handle nested metrics
            if '.' in metric_name:
                keys = metric_name.split('.')
                value = analytics
                for key in keys:
                    value = value.get(key)
                    if value is None:
                        return None
                return float(value)
            else:
                return float(analytics.get(metric_name))
        except (TypeError, ValueError, KeyError):
            return None
    
    def _evaluate_condition(self, value: float, operator: str, threshold: float) -> bool:
        """Evaluate alert condition"""
        operators = {
            ">": lambda v, t: v > t,
            ">=": lambda v, t: v >= t,
            "<": lambda v, t: v < t,
            "<=": lambda v, t: v <= t,
            "==": lambda v, t: abs(v - t) < 1e-9,
            "!=": lambda v, t: abs(v - t) >= 1e-9
        }
        
        op_func = operators.get(operator)
        if op_func is None:
            logger.error(f"Invalid operator: {operator}")
            return False
        
        return op_func(value, threshold)
    
    def _trigger_alert(self, rule_id: str, rule: Dict, value: float, analytics: Dict):
        """Record an alert trigger"""
        trigger = {
            "id": str(uuid.uuid4()),
            "rule_id": rule_id,
            "rule_name": rule["name"],
            "timestamp": datetime.utcnow().isoformat(),
            "metric": rule["metric"],
            "value": value,
            "threshold": rule["threshold"],
            "operator": rule["operator"],
            "symbol_a": analytics.get("symbol_a"),
            "symbol_b": analytics.get("symbol_b")
        }
        
        self.triggers.insert(0, trigger)  # Add to front
        
        # Limit size
        if len(self.triggers) > self.max_triggers:
            self.triggers = self.triggers[:self.max_triggers]
        
        logger.warning(
            f"🚨 ALERT: {rule['name']} - {rule['metric']} = {value:.4f} "
            f"{rule['operator']} {rule['threshold']}"
        )
    
    def get_recent_triggers(self, limit: int = 50) -> List[Dict]:
        """Get recent alert triggers"""
        return self.triggers[:limit]
    
    def clear_triggers(self):
        """Clear all alert triggers"""
        self.triggers.clear()
        logger.info("Cleared all alert triggers")