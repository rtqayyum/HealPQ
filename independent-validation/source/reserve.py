"""Serial ledger in integer microbytes. Provide an independent ledger per budget."""
from decimal import Decimal
class Account:
    UNIT=10**6
    def __init__(self,attempts,payload,confirm_omissions=False):
        self.increment=int(Decimal(str(payload))*self.UNIT)
        self.budget=int(attempts)
        if self.increment<0 or attempts!=self.budget or attempts<0:raise ValueError('invalid allowances')
        self.a=self.w=self.requests=0
        self.refund_allowed=confirm_omissions
        self.pending=False

    def start(self):
        self.pending=False
        self.a+=self.budget;self.w+=self.increment;self.requests+=1

    def reserve(self,charge):
        if charge not in (0,1):raise ValueError('charge must be binary')
        self.pending=False
        if self.w<352*self.UNIT or self.a<charge:return False
        self.a-=charge;self.w-=352*self.UNIT
        self.pending=True
        return True

    def no_ack_emitted(self):
        """Use only with trusted evidence of non-emission. A timeout is insufficient."""
        if not self.pending:raise RuntimeError('no outstanding reservation')
        if self.refund_allowed:self.w+=48*self.UNIT
        self.pending=False
