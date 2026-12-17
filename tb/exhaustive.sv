module exhaustive;
    reg [4:0] x;
    wire [2:0] good;
    wire [21:0] detected;

    adder healthy(x,good);

    for (genvar f=0; f<22; f=f+1) begin : copies
        wire [2:0] bad;
        adder #(.SITE(f/2),.STUCK(f%2)) dut(x,bad);
        assign detected[f] = |(bad ^ good);
    end

    initial begin
        for (integer i=0; i<32; i=i+1) begin
            x=i;
            #1;
            if (good !== ((i>>3)+((i>>1)&3)+(i&1)))
                $fatal(1,"Arithmetic mismatch at input %0d",i);
            $display("ROW %0d %b",i,detected);
        end
    end
endmodule
