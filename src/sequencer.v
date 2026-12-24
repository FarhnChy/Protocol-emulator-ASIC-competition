// SPDX-License-Identifier: Apache-2.0
`default_nettype none

module sequencer (
    input wire clk,
    input wire rst_n,
    input wire run,
    input wire stop,
    input wire [12:0] reload,
    input wire valid,
    input wire [7:0] instruction,
    input wire [7:0] inputs,
    output reg [4:0] pc,
    output reg running,
    output reg [5:0] pins
);
  reg [5:0] remaining;
  reg [12:0] countdown;
  wire tick = countdown == 0;
  wire [1:0] opcode = instruction[7:6];
  wire [5:0] operand = instruction[5:0];
  localparam [1:0] SET = 2'b00, WAIT_OP = 2'b01, JMP = 2'b10, HALT = 2'b11;
  reg sampled;
  wire sample_input = instruction[7:3] == 5'b11001;
  wire branch_high = instruction[7:4] == 4'he;
  wire halt_request = !valid || (opcode == HALT && !sample_input && !branch_high)
                      || (opcode == JMP && operand > 15);

  always @(posedge clk) begin
    if (!rst_n || stop || (running && tick && remaining == 0 && halt_request)) begin
      countdown <= 0;
      running   <= 0;
      pins      <= 0;
      pc        <= 0;
      remaining <= 0;
      sampled   <= 0;
    end else if (!running) begin
      running <= run;
    end else if (!tick) begin
      countdown <= countdown - 1'b1;
    end else if (remaining != 0) begin
      countdown <= reload;
      remaining <= remaining - 1'b1;
    end else begin
      countdown <= reload;
      // The fifth PC bit lets fall-through reach invalid address 16 safely.
      pc <= pc + 1'b1;
      case (opcode)
        SET:     pins <= operand;
        WAIT_OP: remaining <= operand; // This edge counts as the first wait tick.
        JMP:     pc <= operand[4:0];
        default: begin
          if (sample_input)
            sampled <= inputs[instruction[2:0]];
          else if (branch_high && sampled)
            pc <= {1'b0, instruction[3:0]};
        end
      endcase
    end
  end
endmodule
