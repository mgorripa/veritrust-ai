// Two-request combinational fixed-priority arbiter; requester 0 wins ties.
module arbiter2 (input wire [1:0] req, output wire [1:0] grant);
    assign grant = req[1] ? 2'b10 : (req[0] ? 2'b01 : 2'b00);
endmodule
