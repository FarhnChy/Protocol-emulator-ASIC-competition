// SPDX-License-Identifier: Apache-2.0
`default_nettype none

module program_store (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       write_en,
    input  wire [4:0] address,
    input  wire [7:0] write_data,
    output wire [7:0] read_data,
    output wire read_valid
);
  reg [7:0] words [0:15];
  reg [15:0] valid;
  wire [3:0] index = address[3:0];
  wire in_range = !address[4];

  // Uninitialized storage stays hidden until explicitly written after reset.
  always @(posedge clk) begin
    if (!rst_n) begin
      valid <= 16'b0;
    end else if (write_en && in_range) begin
      words[index] <= write_data;
      valid[index] <= 1'b1;
    end
  end

  assign read_valid = in_range && valid[index];
  assign read_data = read_valid ? words[index] : 8'b0;
endmodule
