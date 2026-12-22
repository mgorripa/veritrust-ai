// Four-entry FIFO with registered read data.
// A simultaneous read makes room for a write even when full.
module fifo4 (
    input wire clk, rst, write_en, read_en,
    input wire [7:0] wdata,
    output reg [7:0] rdata,
    output wire full, empty,
    output reg [2:0] count
);
    reg [7:0] mem [0:3];
    reg [1:0] wptr, rptr;
    assign full = (count == 3'd4);
    assign empty = (count == 3'd0);
    wire do_read = read_en && !empty;
    wire do_write = write_en && (!full || do_read);

    always @(posedge clk) begin
        if (rst) begin
            wptr <= 2'd0;
            rptr <= 2'd0;
            count <= 3'd0;
            rdata <= 8'd0;
        end else begin
            if (do_write) begin
                mem[wptr] <= wdata;
                wptr <= wptr + 2'd1;
            end
            if (do_read) begin
                rdata <= mem[rptr];
                rptr <= rptr + 2'd1;
            end
            if (do_write && !do_read) count <= count + 3'd1;
            if (do_read && !do_write) count <= count - 3'd1;
        end
    end
endmodule
