# Four-entry FIFO behavioral contract
The FIFO stores up to four eight-bit words and reports the number of valid words in `count`.
`full` is asserted only when count equals four; `empty` is asserted only when count equals zero.
A read when nonempty removes the oldest word and registers it on `rdata` at the rising clock edge.
A write when not full appends the incoming word in FIFO order.
When the FIFO is full, a simultaneous read and write must both succeed: the read frees a slot and the new word is appended.
When full without a read, a write must be ignored, without changing occupancy or overwriting valid data.
When empty, a read alone does nothing; a simultaneous read/write counts as a write only.
Synchronous reset clears occupancy and read/write pointers; data memory contents after reset are unspecified.
