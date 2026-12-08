import ast
import operator
import math
from typing import Union, Dict, Any


class SafeCalculator:
    """Safe expression evaluator that replaces eval() with security controls."""
    
    def __init__(self):
        # Define allowed operations
        self.operators = {
            ast.Add: operator.add,
            ast.Sub: operator.sub,
            ast.Mult: operator.mul,
            ast.Div: operator.truediv,
            ast.FloorDiv: operator.floordiv,
            ast.Mod: operator.mod,
            ast.Pow: operator.pow,
            ast.USub: operator.neg,
            ast.UAdd: operator.pos,
        }
        
        # Define allowed functions
        self.functions = {
            'abs': abs,
            'round': round,
            'min': min,
            'max': max,
            'sum': sum,
            'len': len,
            'pow': pow,
            'sqrt': math.sqrt,
            'sin': math.sin,
            'cos': math.cos,
            'tan': math.tan,
            'log': math.log,
            'log10': math.log10,
            'exp': math.exp,
            'ceil': math.ceil,
            'floor': math.floor,
        }
        
        # Define allowed constants
        self.constants = {
            'pi': math.pi,
            'e': math.e,
            'tau': math.tau,
        }
    
    def evaluate(self, expression: str) -> Union[float, int, str]:
        """
        Safely evaluate a mathematical expression.
        
        Args:
            expression: Mathematical expression string
            
        Returns:
            Computed result or error message
        """
        try:
            # Clean and validate expression
            expression = self._clean_expression(expression)
            
            # Parse the expression
            tree = ast.parse(expression, mode='eval')
            
            # Evaluate the AST
            result = self._eval_node(tree.body)
            
            # Validate result
            if isinstance(result, (int, float)):
                if math.isnan(result) or math.isinf(result):
                    return "Error: Result is not a valid number"
                if abs(result) > 1e15:  # Prevent extremely large numbers
                    return "Error: Result too large"
                return result
            else:
                return f"Error: Invalid result type: {type(result)}"
                
        except SyntaxError:
            return "Error: Invalid expression syntax"
        except ZeroDivisionError:
            return "Error: Division by zero"
        except OverflowError:
            return "Error: Number too large to compute"
        except Exception as e:
            return f"Error: {str(e)}"
    
    def _clean_expression(self, expression: str) -> str:
        """Clean and validate the expression string."""
        # Remove extra whitespace
        expression = ' '.join(expression.split())
        
        # Check for dangerous patterns
        dangerous_patterns = [
            'import', 'exec', 'eval', 'open', 'file', 'read', 'write',
            '__', 'lambda', 'for', 'while', 'if', 'else', 'try', 'except'
        ]
        
        expression_lower = expression.lower()
        for pattern in dangerous_patterns:
            if pattern in expression_lower:
                raise ValueError(f"Potentially dangerous pattern detected: {pattern}")
        
        # Limit expression length
        if len(expression) > 1000:
            raise ValueError("Expression too long")
        
        return expression
    
    def _eval_node(self, node: ast.AST) -> Union[float, int]:
        """Recursively evaluate an AST node."""
        if isinstance(node, ast.Constant):  # Python 3.8+
            return node.value
        elif hasattr(ast, 'Num') and isinstance(node, ast.Num):  # Python < 3.8
            return node.n
        elif isinstance(node, ast.BinOp):
            left = self._eval_node(node.left)
            right = self._eval_node(node.right)
            if type(node.op) not in self.operators:
                raise ValueError(f"Unsupported operator: {type(node.op).__name__}")
            return self.operators[type(node.op)](left, right)
        elif isinstance(node, ast.UnaryOp):
            operand = self._eval_node(node.operand)
            if type(node.op) not in self.operators:
                raise ValueError(f"Unsupported unary operator: {type(node.op).__name__}")
            return self.operators[type(node.op)](operand)
        elif isinstance(node, ast.Call):
            func_name = node.func.id if isinstance(node.func, ast.Name) else None
            if func_name not in self.functions:
                raise ValueError(f"Unsupported function: {func_name}")
            
            args = [self._eval_node(arg) for arg in node.args]
            return self.functions[func_name](*args)
        elif isinstance(node, ast.Name):
            if node.id in self.constants:
                return self.constants[node.id]
            else:
                raise ValueError(f"Undefined variable: {node.id}")
        elif isinstance(node, ast.List):
            return [self._eval_node(item) for item in node.elts]
        elif isinstance(node, ast.Tuple):
            return tuple(self._eval_node(item) for item in node.elts)
        else:
            raise ValueError(f"Unsupported node type: {type(node).__name__}")


# Global calculator instance
_calculator = None


def get_calculator() -> SafeCalculator:
    """Get global safe calculator instance."""
    global _calculator
    if _calculator is None:
        _calculator = SafeCalculator()
    return _calculator


def calculate_expression(expression: str) -> Union[float, int, str]:
    """Calculate expression using safe calculator."""
    calculator = get_calculator()
    return calculator.evaluate(expression)