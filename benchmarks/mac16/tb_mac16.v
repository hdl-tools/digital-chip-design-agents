// tb_mac16.v — Latency-parameterized self-checking testbench for mac16 variants
`timescale 1ns/1ps
module tb_mac16;
    parameter LATENCY = 1;

    reg        clk = 0;
    reg        rst_n = 0;
    reg        valid_in = 0;
    reg        clr = 0;
    reg [15:0] a = 0;
    reg [15:0] b = 0;
    wire       valid_out;
    wire [31:0] acc_out;

    always #5 clk = ~clk;

    mac16 dut (
        .clk(clk), .rst_n(rst_n), .valid_in(valid_in), .clr(clr),
        .a(a), .b(b), .valid_out(valid_out), .acc_out(acc_out)
    );

    // Golden shift register matching LATENCY cycles
    reg [31:0] exp_acc_pipe [0:LATENCY-1];
    reg        exp_val_pipe [0:LATENCY-1];
    reg [31:0] golden_acc;
    integer    i, cyc, errors;

    task automatic step(input reg v, input reg c, input reg [15:0] av, input reg [15:0] bv);
        reg [31:0] next_acc;
        begin
            @(negedge clk);
            valid_in = v;
            clr      = c;
            a        = av;
            b        = bv;

            if (c) next_acc = v ? (av * bv) : 32'd0;
            else if (v) next_acc = golden_acc + (av * bv);
            else next_acc = golden_acc;
            golden_acc = next_acc;

            for (i = LATENCY-1; i > 0; i = i - 1) begin
                exp_acc_pipe[i] = exp_acc_pipe[i-1];
                exp_val_pipe[i] = exp_val_pipe[i-1];
            end
            exp_acc_pipe[0] = golden_acc;
            exp_val_pipe[0] = v;

            @(posedge clk);
            #1;
            if (exp_val_pipe[LATENCY-1] !== valid_out) begin
                $display("FAIL cyc=%0d: valid_out=%b exp=%b", cyc, valid_out, exp_val_pipe[LATENCY-1]);
                errors = errors + 1;
            end
            if (exp_val_pipe[LATENCY-1] && (acc_out !== exp_acc_pipe[LATENCY-1])) begin
                $display("FAIL cyc=%0d: acc_out=%0h exp=%0h", cyc, acc_out, exp_acc_pipe[LATENCY-1]);
                errors = errors + 1;
            end
            cyc = cyc + 1;
        end
    endtask

    initial begin
        errors = 0;
        cyc = 0;
        golden_acc = 32'd0;
        for (i = 0; i < LATENCY; i = i + 1) begin
            exp_acc_pipe[i] = 32'd0;
            exp_val_pipe[i] = 1'b0;
        end

        rst_n = 0;
        repeat (3) @(posedge clk);
        rst_n = 1;
        @(posedge clk);

        // Edge cases + deterministic pseudo-random vectors
        step(1, 1, 16'h0000, 16'h0000);
        step(1, 0, 16'h0003, 16'h0007);
        step(1, 0, 16'h00ff, 16'h00ff);
        step(1, 1, 16'hffff, 16'hffff);
        step(0, 0, 16'h1234, 16'h5678);
        step(1, 1, 16'h0101, 16'h0203);
        step(1, 0, 16'h0f0f, 16'h0a0b);
        step(1, 0, 16'h1234, 16'h0010);
        step(0, 1, 16'h0000, 16'h0000);
        step(1, 0, 16'habcd, 16'h0002);
        // Drain pipeline
        repeat (LATENCY + 2) step(0, 0, 16'h0, 16'h0);

        if (errors == 0) begin
            $display("PASS: mac16 (LATENCY=%0d) passed %0d cycles with 0 errors", LATENCY, cyc);
            $finish;
        end else begin
            $display("FAIL: %0d errors", errors);
            $fatal(1);
        end
    end
endmodule
