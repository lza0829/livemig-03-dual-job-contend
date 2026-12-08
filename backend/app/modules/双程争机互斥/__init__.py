"""双程争机互斥 · 一椅一名牌。

- dual_job_gate：入口空桩，令牌核验、双活留证、半写检测、清残、揭证、可迁徽裁决
- lock_guest_first：锁序客先（先客机档后认领席）
- lock_seat_first：锁序席先（先认领席后客机档）
"""
from app.modules.双程争机互斥 import lock_guest_first, lock_seat_first
from app.modules.双程争机互斥.dual_job_gate import 开迁闸

__all__ = ["开迁闸", "lock_guest_first", "lock_seat_first"]
