# Two-request fixed-priority arbitration contract
`req[0]` has strictly higher priority than `req[1]`.
Grant must be one-hot-or-zero and may never grant to a requester that is not requesting.
When no request is active, grant is `2'b00`.
When only requester 0 is active, grant is `2'b01`; when only requester 1 is active, grant is `2'b10`.
When both requesters are active, grant must be `2'b01`, not two simultaneous grants.
The interface is purely combinational and does not have history or clock state.
