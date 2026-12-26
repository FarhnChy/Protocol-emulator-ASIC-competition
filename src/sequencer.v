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
    input wire sda,
    output reg [1:0] drive_low,
    output reg [7:0] result,
    output reg status,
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
  reg [2:0] count;
  reg rx_meta, rx;
  always @(posedge clk) begin
    rx_meta <= !rst_n || inputs[0];
    rx <= !rst_n || rx_meta;
  end

  wire next_bit = instruction[7:4] == 4'hf;
  wire serial_op = instruction[7:4] == 4'hd;
  wire halt_request = !valid || (opcode == HALT && !sample_input && !branch_high
                      && !next_bit && !serial_op && instruction != 8'hc1 && instruction != 8'hc2)
                      || (opcode == JMP && operand > 15);

  always @(posedge clk) begin
    if (!rst_n || stop || (running && tick && remaining == 0 && halt_request)) begin
      countdown <= 0;
      running   <= 0;
      if (!rst_n || stop || !valid || instruction != 8'hc3)
        pins <= 0;
      pc        <= 0;
      remaining <= 0;
      sampled   <= 0;
      drive_low <= 0;
      count <= 0;
      if (!rst_n) begin
        result <= 0;
        status <= 0;
      end
    end else if (!running) begin
      running <= run;
      if (run) begin
        pins <= 0;
        result <= inputs;
        status <= 0;
      end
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
          else if (next_bit) begin
            count <= count + 1'b1;
            if (count != 7)
              pc <= {1'b0, instruction[3:0]};
          end else if (serial_op) begin
            case (instruction[3:0])
              0, 1, 2, 3: drive_low <= instruction[1:0];
              4: drive_low <= {1'b1, !result[7]};
              5: begin
                drive_low[1] <= 0;
                result <= {result[6:0], 1'b0};
              end
              6: drive_low[1] <= 1;
              7: status <= sda;
              8, 9: pins[1:0] <= {instruction[0], result[7]};
              10, 11: begin
                pins[1] <= instruction[0];
                result <= {result[6:0], inputs[0]};
              end
              12: result <= {rx, result[7:1]};
              13, 14, 15: begin
                drive_low <= instruction[1:0];
                remaining <= 2;
              end
              default: ;
            endcase
          end else if (instruction == 8'hc1 && rx) begin
            pc <= pc;
            countdown <= 0;
          end else if (instruction == 8'hc2) begin
            sampled <= rx;
            status <= rx;
          end
        end
      endcase
    end
  end
endmodule
