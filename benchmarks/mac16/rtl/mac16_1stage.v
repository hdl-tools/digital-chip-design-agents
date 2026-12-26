// mac16_1stage.v — Single-cycle 16x16->32 unsigned MAC (conservative area, long critical path)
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
    wire [31:0] prod = a * b;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            acc_out   <= 32'd0;
            valid_out <= 1'b0;
        end else begin
            valid_out <= valid_in;
            if (clr) begin
                acc_out <= valid_in ? prod : 32'd0;
            end else if (valid_in) begin
                acc_out <= acc_out + prod;
            end
        end
    end
endmodule
