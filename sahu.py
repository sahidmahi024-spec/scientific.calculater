import tkinter as tk
from tkinter import messagebox
import math, random, re, ast, operator

# ---------------------- Safe Evaluator ----------------------

class SafeEvaluator:
    def _init_(self, degree_mode=True, variables=None, ans=0.0):
        self.degree_mode = degree_mode
        self.variables = variables or {chr(c): 0.0 for c in range(ord('a'), ord('z') + 1)}
        self.ans = ans
        # operator mapping
        self.binops = {
            ast.Add: operator.add,
            ast.Sub: operator.sub,
            ast.Mult: operator.mul,
            ast.Div: operator.truediv,
            ast.Mod: operator.mod,
            ast.Pow: operator.pow,
        }
        self.unops = {ast.UAdd: operator.pos, ast.USub: operator.neg}

    # degree/radian aware trig wrappers
    def _r(self, x):  # to radians if degree mode
        return math.radians(x) if self.degree_mode else x

    def _d(self, x):  # to degrees if degree mode
        return math.degrees(x) if self.degree_mode else x

    def fact(self, x):
        n = int(x)
        if n < 0 or abs(x - n) > 1e-12:
            return math.nan
        return math.factorial(n)

    def cbrt(self, x):
        # handle negative values nicely
        return math.copysign(abs(x) ** (1.0 / 3.0), x)

    def pow10(self, x):
        return 10.0 ** x

    def env(self):
        # Allowed names/functions
        return {
            # constants
            "pi": math.pi,
            "e": math.e,
            "ANS": float(self.ans),

            # degree-mode aware trig
            "sin": lambda x: math.sin(self._r(x)),
            "cos": lambda x: math.cos(self._r(x)),
            "tan": lambda x: math.tan(self._r(x)),
            "asin": lambda x: self._d(math.asin(x)),
            "acos": lambda x: self._d(math.acos(x)),
            "atan": lambda x: self._d(math.atan(x)),

            # logs & exp
            "log": lambda x: math.log10(x),
            "ln": lambda x: math.log(x),
            "exp": lambda x: math.exp(x),
            "pow10": self.pow10,

            # roots & misc
            "sqrt": lambda x: math.sqrt(x),
            "cbrt": self.cbrt,
            "fact": self.fact,
            "rand": lambda: random.random(),
            # also allow abs
            "abs": abs,
            # variables a-z (float)
            **self.variables,
        }

    def _preprocess(self, expr: str) -> str:
        if not expr:
            return "0"

        # Replace tokens to pythonic forms
        s = expr

        # constants
        s = s.replace("π", "pi")
        # our constant button inserts "EE" to avoid clashing with variable 'e'
        s = s.replace("EE", "e")

        # functions/tokens
        s = s.replace("√", "sqrt")
        s = s.replace("∛", "cbrt")

        # power: ^ -> **
        s = s.replace("^", "")

        # 10^x and e^x button styles:
        # we insert "10^(" -> turn into "pow10(" by replacing "10**(" pattern
        s = re.sub(r"10\\\(", "pow10(", s)
        # e^x button could have inserted "exp(" already in UI; if not, support e**(
        # (no change needed if UI inserts exp()

        # factorial: turn "x!" into "fact(x)"
        # repeatedly replace n! and )! cases
        def repl_fact(m):
            inner = m.group(1)
            return f"fact({inner})"

        # Replace number! and parenthesized expr!
        # e.g., 5! -> fact(5), (2+3)! -> fact((2+3))
        for _ in range(10):  # apply multiple times for nested cases
            new_s = re.sub(r"(\d+(?:\.\d+)?)\s*!", repl_fact, s)
            new_s = re.sub(r"(\([^()]\))\s!", repl_fact, new_s)
            if new_s == s:
                break
            s = new_s

        # random token
        s = s.replace("Rnd", "rand()")

        return s

    def eval(self, expr: str) -> float:
        code = self._preprocess(expr)
        node = ast.parse(code, mode="eval")

        def _eval(n):
            if isinstance(n, ast.Expression):
                return _eval(n.body)
            if isinstance(n, ast.Constant):  # py3.8+
                if isinstance(n.value, (int, float)):
                    return float(n.value)
                raise ValueError("Invalid constant.")
            if isinstance(n, ast.Num):  # older versions
                return float(n.n)
            if isinstance(n, ast.Name):
                env = self.env()
                if n.id in env:
                    return env[n.id]
                raise ValueError(f"Unknown name: {n.id}")
            if isinstance(n, ast.BinOp) and type(n.op) in self.binops:
                return self.binops[type(n.op)](_eval(n.left), _eval(n.right))
            if isinstance(n, ast.UnaryOp) and type(n.op) in self.unops:
                return self.unops[type(n.op)](_eval(n.operand))
            if isinstance(n, ast.Call):
                if isinstance(n.func, ast.Name):
                    env = self.env()
                    name = n.func.id
                    if name not in env or not callable(env[name]):
                        raise ValueError(f"Unknown function: {name}")
                    args = [_eval(a) for a in n.args]
                    if len(args) == 0:
                        # allow rand() with zero args
                        return env[name]()
                    elif len(args) == 1:
                        return env[name](args[0])
                    else:
                        # allow e.g. pow, but we don't expose pow; keep 1-arg funcs to keep it simple
                        raise ValueError("Only single-argument functions supported.")
                else:
                    raise ValueError("Only simple function calls allowed.")
            if isinstance(n, ast.Tuple):
                # Not supported
                raise ValueError("Tuples not allowed.")
            raise ValueError("Invalid expression.")
        return float(_eval(node))

# ---------------------- GUI ----------------------

class SciCalc:
    def _init_(self, root):
        self.root = root
        root.title("Scientific Calculator (Python)")
        root.configure(bg="#222")

        self.expression = ""
        self.memory = 0.0
        self.ans = 0.0
        self.degree_mode = True
        self.store_mode = False
        self.variables = {chr(c): 0.0 for c in range(ord('a'), ord('z') + 1)}

        # Display
        self.display_var = tk.StringVar(value="0")
        self.mode_var = tk.StringVar(value="Mode: Degrees")

        display = tk.Entry(root, textvariable=self.display_var, font=("Consolas", 18),
                           fg="lime", bg="black", bd=0, relief="flat", justify="right")
        display.grid(row=0, column=0, columnspan=6, sticky="nsew", padx=10, pady=(10, 4))

        mode_lbl = tk.Label(root, textvariable=self.mode_var, fg="cyan", bg="#222", anchor="e")
        mode_lbl.grid(row=1, column=0, columnspan=6, sticky="nsew", padx=10, pady=(0, 8))

        # Buttons layout (6 columns)
        buttons = [
            ("(",")","π","EE","ANS","C"),
            ("sin","cos","tan","asin","acos","atan"),
            ("log","ln","10^(","exp(","√(","∛("),
            ("^","!","M+","M-","MR","MODE"),
            ("7","8","9","/","⌫","Rnd"),
            ("4","5","6","*","-","+"),
            ("1","2","3","(",")","="),
            ("0",".","+/-","STORE","a","b"),
        ]
        # Create buttons
        row_offset = 2
        for r, row in enumerate(buttons):
            for c, label in enumerate(row):
                tk.Button(root, text=label, width=5, height=2, bg="#555", fg="white",
                          activebackground="#777", relief="flat",
                          command=lambda t=label: self.on_button(t)).grid(
                    row=row_offset + r, column=c, padx=4, pady=4, sticky="nsew"
                )

        # Fill last rows with variable buttons c..z in a small grid beneath
        var_frame = tk.Frame(root, bg="#222")
        var_frame.grid(row=row_offset + len(buttons), column=0, columnspan=6, padx=6, pady=(6,10), sticky="nsew")

        var_letters = [chr(c) for c in range(ord('c'), ord('z') + 1)]
        cols = 12
        for i, ch in enumerate(var_letters):
            tk.Button(var_frame, text=ch, width=3, bg="#444", fg="white", relief="flat",
                      activebackground="#666",
                      command=lambda t=ch: self.on_button(t)).grid(row=i // cols, column=i % cols, padx=2, pady=2)

        # Configure grid weights
        for i in range(6):
            root.grid_columnconfigure(i, weight=1)
        for i in range(row_offset + len(buttons) + 1):
            root.grid_rowconfigure(i, weight=0)
        root.grid_rowconfigure(0, weight=0)

        # Keyboard support
        root.bind("<Key>", self.on_key)

    def set_display(self, val):
        self.display_var.set(val if val else "0")

    def append(self, s):
        self.expression += s
        self.set_display(self.expression)

    def backspace(self):
        self.expression = self.expression[:-1]
        self.set_display(self.expression)

    def toggle_mode(self):
        self.degree_mode = not self.degree_mode
        self.mode_var.set("Mode: " + ("Degrees" if self.degree_mode else "Radians"))

    def evaluate(self):
        try:
            evaluator = SafeEvaluator(self.degree_mode, dict(self.variables), self.ans)
            res = evaluator.eval(self.expression if self.expression else self.display_var.get())
            if math.isfinite(res):
                self.ans = res
            self.expression = str(res)
            self.set_display(self.expression)
        except Exception as e:
            self.expression = ""
            self.set_display("Error")

    def on_button(self, label):
        try:
            # special controls
            if label == "C":
                self.expression = ""
                self.set_display("0")
                return
            if label == "⌫":
                self.backspace()
                return
            if label == "=":
                self.evaluate()
                return
            if label == "ANS":
                self.append("ANS")
                return
            if label == "M+":
                try:
                    self.memory += float(self.display_var.get())
                except:
                    pass
                return
            if label == "M-":
                try:
                    self.memory -= float(self.display_var.get())
                except:
                    pass
                return
            if label == "MR":
                self.append(str(self.memory))
                return
            if label == "MODE":
                self.toggle_mode()
                return
            if label == "+/-":
                if self.expression.startswith("-"):
                    self.expression = self.expression[1:]
                else:
                    self.expression = "-" + self.expression if self.expression else "-"
                self.set_display(self.expression)
                return
            if label == "STORE":
                self.store_mode = True
                messagebox.showinfo("Store", "Store mode ON: click a letter a–z to save current value.")
                return

            # store to variable?
            if label.isalpha() and len(label) == 1 and label.islower():
                if self.store_mode:
                    try:
                        self.variables[label] = float(self.display_var.get())
                    except:
                        self.variables[label] = 0.0
                    self.store_mode = False
                    messagebox.showinfo("Stored", f"{label} = {self.variables[label]}")
                else:
                    self.append(label)
                return

            # functions to auto-insert "(" if missing
            auto_call = {"sin","cos","tan","asin","acos","atan","log","ln","sqrt(","∛(","√(","exp(","pow10("}
            if label in {"√(", "∛(", "exp(", "10^("}:
                # map special
                if label == "√(":
                    self.append("sqrt(")
                elif label == "∛(":
                    self.append("cbrt(")
                elif label == "exp(":
                    self.append("exp(")
                elif label == "10^(":
                    # we will preprocess 10**( -> pow10(, so insert that directly:
                    self.append("10^(")
                return
            if label in {"sin","cos","tan","asin","acos","atan","log","ln"}:
                self.append(label + "(")
                return

            # constants
            if label == "π":
                self.append("π")
                return
            if label == "EE":
                self.append("EE")
                return
            if label == "Rnd":
                self.append("Rnd")
                return

            # factorial
            if label == "!":
                self.append("!")
                return

            # power operator
            if label == "^":
                self.append("^")
                return

            # everything else (digits, operators, parentheses, dot)
            self.append(label)

        except Exception:
            self.set_display("Error")
            self.expression = ""

    def on_key(self, event: tk.Event):
        ch = event.char
        if ch in "0123456789.+-*/()%":
            self.append(ch)
        elif ch == "\r":
            self.evaluate()
        elif event.keysym == "BackSpace":
            self.backspace()
        elif ch in "abcdefghijklmnopqrstuvwxyz":
            self.on_button(ch)
        # ignore others

if _name_ == "_main_":
    root = tk.Tk()
    app = SciCalc(root)
    root.mainloop()