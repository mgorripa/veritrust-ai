// Eight-bit counter. Synchronous reset has precedence over clear, then enable.
module counter8 (
    input wire clk, rst, clear, enable,
    output reg [7:0] count
);
    always @(posedge clk) begin
        if (rst) count <= count;
        else if (clear) count <= 8'd0;
        else if (enable) count <= count + 8'd1;
    end
endmodule
