// SPDX-License-Identifier: Apache-2.0
`default_nettype none

module sequencer (
    input wire clk,
    input wire rst_n,
    input wire run,
    input wire arm_rx,
    input wire stream,
    output reg streaming,
    output wire frame_done,
    output wire frame_ok,
    output reg last_sample,
    input wire stop,
    input wire sda,
    input wire bus_enabled,
    output reg [1:0] pull_low,
    input wire [12:0] reload,
    input wire valid,
    input wire [7:0] instruction,
    input wire [7:0] inputs,
    output reg [4:0] pc,
    output reg running,
    output reg [5:0] pins,
    output reg [7:0] received,
    output reg [3:0] received_count
);
  reg [5:0] remaining;
  reg [12:0] countdown;
  wire tick = countdown == 0;
  // In triggered mode, use the same synchronized signal for timing and data.
  (* async_reg = "true" *) reg rx_meta, rx_sync;
  reg rx_mode;
  localparam [1:0] EXECUTE = 0, WAIT_IDLE = 1, WAIT_START = 2, CHECK_START = 3;
  reg [1:0] rx_state;
  wire executing = rx_state == EXECUTE;
  wire input_bit = rx_mode && instruction[2:0] == 0 ? rx_sync : inputs[instruction[2:0]];
  always @(posedge clk) begin
    // Discard host data left in the synchronizer during program loading.
    rx_meta <= rst_n && rx_mode && inputs[0];
    rx_sync <= rst_n && rx_mode && rx_meta;
  end
  wire [1:0] opcode = instruction[7:6];
  wire [5:0] operand = instruction[5:0];
  localparam [1:0] SET = 2'b00, WAIT_OP = 2'b01, JMP = 2'b10;
  reg sampled;
  reg pulse_rise, pulse_fall;
  reg capture_pending;
  wire shift_input = instruction[7:3] == 5'b11110;
  wire transfer = instruction[7:3] == 5'b11111;
  wire pulse = instruction[7:4] == 4'hd || transfer;
  wire sample_input = instruction[7:3] == 5'b11001;
  // Commit at the stop-bit center, before the next start edge can arrive.
  assign frame_done = streaming && executing && tick && !stop && valid &&
                      !pulse_rise && remaining == 0 && instruction == 8'hc8;
  assign frame_ok = rx_sync && received_count == 8;
  wire branch_high = instruction[7:4] == 4'he;
  wire drive = instruction[7:2] == 6'b110001;
  wire bus_bit = instruction[7:2] == 6'b110000 && instruction[1:0] != 0;
  reg [1:0] phase;
  reg [1:0] bit_index;
  wire nibble = bus_enabled && instruction[7:4] == 4'ha;
  wire [3:0] bits = instruction[3:0];
  wire read_bit = instruction == 8'hc3 && phase == 3;
  wire halt_request = !valid || instruction == 8'hc0
                      || (opcode == JMP && operand > 15 && !nibble);

  // Keep the last eight samples available after STOP or HALT.
  always @(posedge clk) begin
    if (!rst_n || (!running && run && !stop)) begin
      received <= 0;
      received_count <= 0;
      last_sample <= 0;
    end else if (frame_done) begin
      received_count <= 0;
      last_sample <= rx_sync;
    end else if (running && executing && tick && !stop && remaining == 0) begin
      if (!pulse_rise && valid && sample_input)
        last_sample <= input_bit;
      else if (!pulse_rise && valid && read_bit)
        last_sample <= sda;
      if (pulse_rise ? capture_pending : (valid && (shift_input || read_bit))) begin
        if (rx_mode && !pulse_rise && shift_input)
          received <= {input_bit, received[7:1]};
        else
          received <= {received[6:0], pulse_rise ? inputs[0] : read_bit ? sda : input_bit};
        if (received_count < 8)
          received_count <= received_count + 1'b1;
      end
    end
  end

  always @(posedge clk) begin
    if (!rst_n || stop || (running && executing && tick && !pulse_rise && remaining == 0 && halt_request)) begin
      rx_state <= EXECUTE;
      rx_mode <= 0;
      streaming <= 0;
      pulse_rise <= 0;
      phase <= 0;
      bit_index <= 0;
      pull_low <= 0;
      capture_pending <= 0;
      pulse_fall <= 0;
      countdown <= 0;
      running   <= 0;
      pins      <= 0;
      pc        <= 0;
      remaining <= 0;
      sampled   <= 0;
    end else if (!running) begin
      running <= run;
      if (run && arm_rx) begin
        rx_mode <= 1;
        streaming <= stream;
        rx_state <= WAIT_IDLE;
      end
    end else if (rx_state == WAIT_IDLE) begin
      if (rx_sync)
        rx_state <= WAIT_START;
    end else if (rx_state == WAIT_START) begin
      if (!rx_sync) begin
        countdown <= reload >> 1;
        rx_state <= CHECK_START;
      end
    end else if (!tick) begin
      countdown <= countdown - 1'b1;
    end else if (rx_state == CHECK_START) begin
      // Reject a short low glitch. Word zero runs one bit after mid-start.
      rx_state <= rx_sync ? WAIT_START : EXECUTE;
      countdown <= rx_sync ? 13'd0 : reload;
    end else if (frame_done) begin
      pc <= 0;
      countdown <= 0;
      sampled <= 0;
      rx_state <= rx_sync ? WAIT_START : WAIT_IDLE;
    end else if (pulse_rise) begin
      // Finish the current instruction before decoding the next word.
      countdown <= reload;
      pins[0] <= 1;
      pulse_rise <= 0;
      pulse_fall <= 1;
    end else if (remaining != 0) begin
      countdown <= reload;
      remaining <= remaining - 1'b1;
    end else begin
      countdown <= reload;
      // SET or another PULSE can replace the whole bus on this edge.
      if (pulse_fall)
        pins[0] <= 0;
      pulse_fall <= 0;
      // The fifth PC bit lets fall-through reach invalid address 16 safely.
      pc <= pc + 1'b1;
      if (bus_bit || nibble) begin
        // Each bit uses two low ticks followed by two high ticks.
        if (phase != 3 || (nibble && bit_index != 3))
          pc <= pc;
        phase <= phase + 1'b1;
        case (phase)
          0: pull_low[0] <= 1;
          1: pull_low[1] <= nibble ? !bits[2'd3 - bit_index] : instruction == 8'hc1;
          2: pull_low[0] <= 0;
          3: begin
            if (nibble)
              bit_index <= bit_index + 1'b1;
            if (read_bit)
              sampled <= sda;
          end
        endcase
      end else case (opcode)
        SET:     pins <= operand;
        WAIT_OP: remaining <= operand; // This edge counts as the first wait tick.
        JMP:     pc <= operand[4:0];
        default: begin
          if (drive)
            pull_low <= instruction[1:0];
          else if (pulse) begin
            pins <= {1'b0, !transfer && instruction[3], instruction[2:0], 1'b0};
            capture_pending <= transfer;
            pulse_rise <= 1;
          end else if (sample_input)
            sampled <= input_bit;
          else if (branch_high && sampled)
            pc <= {1'b0, instruction[3:0]};
        end
      endcase
    end
  end
endmodule
