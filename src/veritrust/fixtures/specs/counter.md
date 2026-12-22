# Eight-bit synchronous counter contract
`count` is an unsigned eight-bit state that wraps naturally modulo 256.
At a rising clock edge, `rst` has highest priority and forces count to zero.
When reset is inactive, `clear` has higher priority than `enable` and forces count to zero.
When neither reset nor clear is active, enable increments count by exactly one.
When no control is asserted, count holds its previous value.
Reset and clear are synchronous, never asynchronous.
