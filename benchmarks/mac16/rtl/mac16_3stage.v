// mac16_3stage.v — 3-stage pipelined 16x16->32 unsigned MAC (aggressive frequency)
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
    wire [7:0] a_lo = a[7:0];
    wire [7:0] a_hi = a[15:8];
    wire [7:0] b_lo = b[7:0];
    wire [7:0] b_hi = b[15:8];

    // Stage 1 registers: 4 x 8x8 partial products
    reg [15:0] p_ll_r;
    reg [15:0] p_lh_r;
    reg [15:0] p_hl_r;
    reg [15:0] p_hh_r;
    reg        v1_r;
    reg        clr1_r;

    // Stage 2 registers: full 32-bit product
    reg [31:0] prod_r;
    reg        v2_r;
    reg        clr2_r;

    wire [16:0] mid_sum = {1'b0, p_lh_r} + {1'b0, p_hl_r};
    wire [31:0] prod_comb = {p_hh_r, p_ll_r} + {7'd0, mid_sum, 8'd0};

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            p_ll_r    <= 16'd0;
            p_lh_r    <= 16'd0;
            p_hl_r    <= 16'd0;
            p_hh_r    <= 16'd0;
            v1_r      <= 1'b0;
            clr1_r    <= 1'b0;
            prod_r    <= 32'd0;
            v2_r      <= 1'b0;
            clr2_r    <= 1'b0;
            acc_out   <= 32'd0;
            valid_out <= 1'b0;
        end else begin
            // Stage 1: 8x8 sub-multiplications
            p_ll_r <= a_lo * b_lo;
            p_lh_r <= a_lo * b_hi;
            p_hl_r <= a_hi * b_lo;
            p_hh_r <= a_hi * b_hi;
            v1_r   <= valid_in;
            clr1_r <= clr;

            // Stage 2: partial product recombination
            prod_r <= prod_comb;
            v2_r   <= v1_r;
            clr2_r <= clr1_r;

            // Stage 3: 32-bit accumulate
            valid_out <= v2_r;
            if (clr2_r) begin
                acc_out <= v2_r ? prod_r : 32'd0;
            end else if (v2_r) begin
                acc_out <= acc_out + prod_r;
            end
        end
    end
endmodule
