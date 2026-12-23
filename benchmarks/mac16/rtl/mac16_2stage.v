// mac16_2stage.v — 2-stage pipelined 16x16->32 unsigned MAC (balanced)
module mac16 (
    input  wire        clk,
    input  wire        rst_n,
    input  wire        valid_in,
    input  wire        clr,
    input  wire [15:0] a,
    input  wire [15:0] b,
    output reg         valid_out,
    output reg  [31:0] acc_out
);
    reg [31:0] prod_r;
    reg        v1_r;
    reg        clr1_r;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            prod_r    <= 32'd0;
            v1_r      <= 1'b0;
            clr1_r    <= 1'b0;
            acc_out   <= 32'd0;
            valid_out <= 1'b0;
        end else begin
            // Stage 1: 16x16 multiply
            prod_r <= a * b;
            v1_r   <= valid_in;
            clr1_r <= clr;

            // Stage 2: 32-bit accumulate
            valid_out <= v1_r;
            if (clr1_r) begin
                acc_out <= v1_r ? prod_r : 32'd0;
            end else if (v1_r) begin
                acc_out <= acc_out + prod_r;
            end
        end
    end
endmodule
